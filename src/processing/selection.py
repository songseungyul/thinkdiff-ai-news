"""Select scored items for a digest, before enrichment and publication."""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

from rich.console import Console

from ..ai.analyzer import ContentAnalyzer
from ..ai.errors import AIProviderUnavailableError
from ..ai.prompting.deduplication import SAME_STORY_SYSTEM, TOPIC_DEDUP_SYSTEM, TOPIC_DEDUP_USER
from ..ai.utils import parse_json_response
from ..models import Config, ContentItem
from ..scrapers.twitter import expand_twitter_discussions
from . import deduplication, filtering
from .filtering import BalancedDigestResult


@dataclass
class FilteringPipelineResult:
    """Counts before quotas, plus the final selection and its group statistics."""

    threshold_count: int
    topic_dedup_count: int
    balanced_digest: BalancedDigestResult
    eligible_count: int | None = None
    # Copies of a story that another section already covers.
    cross_profile_removed: int = 0

    @property
    def items(self) -> list[ContentItem]:
        return self.balanced_digest.items

    @property
    def topic_dedup_removed(self) -> int:
        return self.threshold_count - self.topic_dedup_count + self.cross_profile_removed

    @property
    def reanalysis_removed(self) -> int:
        if self.eligible_count is None:
            return 0
        return self.topic_dedup_count - self.eligible_count

    @property
    def balanced_digest_removed(self) -> int:
        return (
            self.topic_dedup_count - self.reanalysis_removed
            - self.cross_profile_removed - len(self.items)
        )


class DigestSelector:
    def __init__(
        self,
        config: Config,
        console: Console,
        icons: dict[str, str],
        get_analyzer: Callable[[], ContentAnalyzer],
    ):
        self.config = config
        self.console = console
        self.icons = icons
        # Filtering an already-scored batch need not initialize an AI client.
        self._get_analyzer = get_analyzer

    async def select(
        self,
        items: list[ContentItem],
        *,
        threshold: float | None = None,
        topic_dedup: bool = True,
        expand_discussions: bool = True,
        apply_balance: bool = True,
        log: bool = True,
    ) -> FilteringPipelineResult:
        candidates = self._eligible_items(items, threshold)
        threshold_count = len(candidates)
        if log:
            self.console.print(
                f"{self.icons['filter']} Selected {threshold_count} items with profile filters\n"
            )

        if topic_dedup:
            candidates = await self._deduplicate_by_profile(candidates, log=log)
        dedup_count = len(candidates)
        if log and dedup_count < threshold_count:
            self.console.print(
                f"{self.icons['cleanup']} Removed {threshold_count - dedup_count} topic duplicates "
                f"→ {dedup_count} unique items\n"
            )

        if expand_discussions:
            changed = await expand_twitter_discussions(
                candidates, self.config.sources.twitter,
                icons=self.icons, log=self.console.print if log else None,
            )
            if changed:
                await self._reanalyze(changed, log=log)
                # Scores can change both eligibility and the order in which quotas fill.
                candidates = self._eligible_items(candidates, threshold)

        eligible_count = len(candidates)
        if topic_dedup:
            candidates = await self._drop_cross_profile_copies(
                candidates, apply_balance=apply_balance, log=log
            )
        balanced = (
            self.balance(candidates, presorted=True, log=log)
            if apply_balance else BalancedDigestResult(items=candidates)
        )
        return FilteringPipelineResult(
            threshold_count=threshold_count,
            topic_dedup_count=dedup_count,
            eligible_count=eligible_count if expand_discussions else None,
            cross_profile_removed=eligible_count - len(candidates),
            balanced_digest=balanced,
        )

    def passes_profile_filter(self, item: ContentItem, threshold: float | None = None) -> bool:
        if not item.processing or not item.processing.analysis:
            return False
        if threshold is None:
            profile = item.processing.classification.profile
            settings = self.config.processing.profile_settings.get(profile)
            threshold = settings.threshold if settings else None
        score = item.processing.analysis.score
        return threshold is None or (score is not None and score >= threshold)

    def _eligible_items(self, items: list[ContentItem], threshold: float | None) -> list[ContentItem]:
        return sorted(
            (item for item in items if self.passes_profile_filter(item, threshold)),
            key=filtering.score_of,
            reverse=True,
        )

    async def _deduplicate_by_profile(self, items: list[ContentItem], *, log: bool) -> list[ContentItem]:
        groups: dict[str, list[ContentItem]] = defaultdict(list)
        for item in items:
            groups[item.processing.classification.profile].append(item)

        # Merges retain the original objects; item.id can be shared across profiles.
        kept: set[int] = set()
        for profile, group in groups.items():
            if self._uses_topic_dedup(profile):
                group = await self.merge_topic_duplicates(group, log=log)
            kept.update(map(id, group))
        return [item for item in items if id(item) in kept]

    def _uses_topic_dedup(self, profile: str) -> bool:
        settings = self.config.processing.profile_settings.get(profile)
        return settings is None or settings.topic_dedup

    async def _drop_cross_profile_copies(
        self, items: list[ContentItem], *, apply_balance: bool, log: bool
    ) -> list[ContentItem]:
        """Keep a story in one section when several sections selected it.

        Only stories that made the digest are compared, so a copy is never
        dropped for one that the quotas then leave out. Dropping a copy lets the
        next story of its group in, which is compared in turn.
        """
        compared: set[int] = set()
        while True:
            selected = self.balance(items, presorted=True, log=False).items if apply_balance else items
            pool = [
                item for item in selected
                if self._uses_topic_dedup(item.processing.classification.profile)
            ]
            if compared.issuperset(map(id, pool)):
                return items
            compared.update(map(id, pool))
            dropped = await self._merge_cross_profile_copies(pool, log=log)
            if not dropped:
                return items
            items = [item for item in items if id(item) not in dropped]

    async def _merge_cross_profile_copies(self, pool: list[ContentItem], *, log: bool) -> set[int]:
        """Merge copies into the section listed first; return the dropped objects' ids."""
        order = {profile: rank for rank, profile in enumerate(self.config.digest.profile_order)}

        def profile_of(item: ContentItem) -> str:
            return item.processing.classification.profile

        if len({profile_of(item) for item in pool}) < 2:
            return set()
        groups = await self._find_topic_groups(pool, log=log)
        dropped: set[int] = set()
        for members in deduplication.topic_clusters(groups, len(pool)):
            ranked = sorted(
                (pool[idx] for idx in members),
                key=lambda item: (order.get(profile_of(item), len(order)), -filtering.score_of(item)),
            )
            for position, copy in enumerate(ranked):
                for kept in ranked[:position]:
                    if id(kept) in dropped or profile_of(kept) == profile_of(copy):
                        continue
                    if not await self._is_same_story(kept, copy, log=log):
                        continue
                    deduplication.merge_content(kept, copy)
                    dropped.add(id(copy))
                    if log:
                        self.console.print(
                            f"   [dim]dedup: keep in {profile_of(kept)}: {kept.title}[/dim]\n"
                            f"   [dim]       drop from {profile_of(copy)}: {copy.title}[/dim]"
                        )
                    break
        return dropped

    async def _is_same_story(self, first: ContentItem, second: ContentItem, *, log: bool) -> bool:
        """Confirm one pair; grouping a long list also joins stories on the same subject."""
        answer = await self._ask(
            SAME_STORY_SYSTEM, deduplication.format_topic_items([first, second]), log=log
        )
        return answer is not None and answer.get("same_story") is True

    async def _ask(self, system: str, user: str, *, log: bool) -> dict | None:
        """Return the model's JSON object, or None on a recoverable failure."""
        try:
            result = parse_json_response(
                await self._get_analyzer().client.complete(system=system, user=user)
            )
        except AIProviderUnavailableError:
            raise
        except Exception as exc:
            if log:
                self.console.print(f"[yellow]  dedup: AI call failed ({exc}), skipping[/yellow]")
            return None
        if result is None and log:
            self.console.print("[yellow]  dedup: could not parse AI response, skipping[/yellow]")
        return result

    async def _find_topic_groups(self, items: list[ContentItem], *, log: bool) -> object:
        result = await self._ask(
            TOPIC_DEDUP_SYSTEM,
            TOPIC_DEDUP_USER.format(items=deduplication.format_topic_items(items)),
            log=log,
        )
        return result.get("duplicates") if result else None

    async def merge_topic_duplicates(
        self, items: list[ContentItem], *, log: bool = True
    ) -> list[ContentItem]:
        """Ask the model for topic groups; keep the originals on a recoverable failure."""
        if len(items) < 2:
            return items

        groups = await self._find_topic_groups(items, log=log)
        if not groups:
            return items
        return deduplication.merge_topic_groups(items, groups, log=self.console.print if log else None)

    async def _reanalyze(self, changed: list[ContentItem], *, log: bool) -> None:
        if log:
            self.console.print(f"   Re-analyzing {len(changed)} Twitter items with reply context...\n")
        previous = [item.processing.analysis for item in changed]
        await self._get_analyzer().analyze_batch(changed)
        for item, analysis in zip(changed, previous):
            # A failed retry must not discard the first pass's valid score.
            if item.processing.analysis.score is None:
                item.processing.analysis = analysis

    def balance(
        self, items: list[ContentItem], *, presorted: bool = False, log: bool = True
    ) -> BalancedDigestResult:
        digest = self.config.digest
        result = filtering.apply_balanced_digest(
            items, digest, presorted=presorted, warn=self.console.print if log else None
        )
        if not log or not result.enabled:
            return result

        self.console.print(
            f"{self.icons['balance']} Balanced digest selected {len(result.items)}/{len(items)} items"
        )
        for key, limit in result.group_limits.items():
            count = result.group_counts.get(key, 0)
            if not count and limit is None:
                continue
            group = digest.category_groups.get(key)
            label = group.name if group and group.name else key
            self.console.print(f"      {self.icons['detail']} {label}: {count}/{limit or 'unlimited'}")
        self.console.print("")
        return result
