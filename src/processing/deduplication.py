"""Cross-source URL matching and merging of AI-identified topic groups."""

import re
from collections import defaultdict
from collections.abc import Callable
from urllib.parse import unquote_plus, urlsplit

from ..extractors.google_news import (
    HEADLINE_ONLY_KEY,
    MERGED_ARTICLE_KEY,
    MIN_ARTICLE_CHARS,
    is_google_news_article,
)
from ..models import ContentItem
from ..scrapers.base import URL_IS_FALLBACK_KEY
from .content import comment_identity
from .filtering import score_of


_TRACKING_QUERY_PARAMETERS = {
    "_ga",
    "dclid",
    "fbclid",
    "gclid",
    "igshid",
    "li_fat_id",
    "mc_cid",
    "mc_eid",
    "msclkid",
    "ttclid",
    "twclid",
    "vero_id",
}


def _deduplication_url_key(url: str) -> tuple[str, str, str, str, int | None, str, str]:
    """Ignore fragments and tracking, preserving other query parts in order."""
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    if (scheme, port) in {("http", 80), ("https", 443)}:
        port = None

    query_parts = []
    for part in parsed.query.split("&") if parsed.query else []:
        name = unquote_plus(part.partition("=")[0]).lower()
        if name.startswith("utm_") or name in _TRACKING_QUERY_PARAMETERS:
            continue
        query_parts.append(part)

    return (
        scheme,
        parsed.username or "",
        parsed.password or "",
        host,
        port,
        parsed.path.rstrip("/") or "/",
        "&".join(query_parts),
    )


def merge_content(primary: ContentItem, dup: ContentItem) -> None:
    """Append distinct source text and typed comments to their respective fields."""
    main = (primary.content or "").strip()
    dup_main = (dup.content or "").strip()
    if dup_main and dup_main not in main:
        header = f"--- From {dup.source_type.value} ---"
        main = f"{main}\n\n{header}\n{dup_main}" if main else f"{header}\n{dup_main}"
    primary.content = main or None

    dup_has_article = (
        len(dup_main) >= MIN_ARTICLE_CHARS
        and not is_google_news_article(str(dup.url))
        and not dup.metadata.get(HEADLINE_ONLY_KEY)
    )
    if dup_has_article and is_google_news_article(str(primary.url)):
        primary.metadata[MERGED_ARTICLE_KEY] = True
    if dup_has_article:
        primary.metadata.pop(HEADLINE_ONLY_KEY, None)

    seen = {comment_identity(comment) for comment in primary.comments}
    for comment in dup.comments:
        identity = comment_identity(comment)
        if identity not in seen:
            seen.add(identity)
            primary.comments.append(comment.model_copy(deep=True))


def _requested_route(item: ContentItem) -> str | tuple[str, ...]:
    if isinstance(item.profile, list):
        return tuple(profile.strip() for profile in item.profile)
    return (item.profile or "auto").strip() or "auto"


def _headline_key(title: str) -> str:
    return re.sub(r"[\W_]+", "", title).casefold()


def _drop_google_news_copies(items: list[ContentItem]) -> list[ContentItem]:
    """Drop Google News headlines that another source delivers in full.

    Google News links hide the publisher URL, so URL matching misses them. Their
    titles end in " - Publisher". Very short headlines are too ambiguous to match.
    """
    direct = {
        (_headline_key(item.title), _requested_route(item))
        for item in items if not is_google_news_article(str(item.url))
    }

    def is_copy(item: ContentItem) -> bool:
        headline = _headline_key(item.title.rpartition(" - ")[0])
        return (
            is_google_news_article(str(item.url))
            and len(headline) >= 10
            and (headline, _requested_route(item)) in direct
        )

    return [item for item in items if not is_copy(item)]


def merge_cross_source_duplicates(items: list[ContentItem]) -> list[ContentItem]:
    """Group by URL and requested profile route, leaving the inputs untouched."""
    items = _drop_google_news_copies(items)
    url_groups: dict[tuple[object, ...], list[ContentItem]] = defaultdict(list)
    for position, item in enumerate(items):
        if item.metadata.get(URL_IS_FALLBACK_KEY):
            # A stand-in URL (e.g. a feed URL) does not identify the entry.
            url_groups[("fallback-url", position)].append(item)
            continue
        url_groups[(_deduplication_url_key(str(item.url)), _requested_route(item))].append(item)

    merged = []
    for group in url_groups.values():
        copies = [item.model_copy(deep=True) for item in group]
        if len(copies) == 1:
            merged.append(copies[0])
            continue

        primary = max(
            copies,
            key=lambda item: len(item.content or "")
            + sum(len(comment.text) for comment in item.comments),
        )
        for item in copies:
            if item is primary:
                continue
            for key, value in item.metadata.items():
                if not primary.metadata.get(key):
                    primary.metadata[key] = value
            merge_content(primary, item)

        primary.metadata["merged_sources"] = list(
            dict.fromkeys(item.source_type.value for item in copies)
        )
        merged.append(primary)

    return merged


def format_topic_items(items: list[ContentItem]) -> str:
    """Number prompt entries in the order used to interpret the AI response."""
    lines = []
    for i, item in enumerate(items):
        analysis = item.processing.analysis if item.processing else None
        tags = ", ".join(analysis.tags) if analysis and analysis.tags else "—"
        summary = analysis.summary if analysis else "—"
        lines.append(f"[{i}] {item.title}\n    Tags: {tags}\n    Summary: {summary}")
    return "\n\n".join(lines)


def topic_clusters(groups: object, size: int) -> list[list[int]]:
    """Discard invalid indices and join overlapping groups transitively."""
    if not isinstance(groups, list):
        return []
    parent = list(range(size))

    def find(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    grouped: set[int] = set()
    for group in groups:
        if not isinstance(group, list):
            continue
        members = sorted({
            idx
            for idx in group
            if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < size
        })
        if len(members) < 2:
            continue
        grouped.update(members)
        for idx in members[1:]:
            parent[find(idx)] = find(members[0])

    clusters: dict[int, list[int]] = defaultdict(list)
    for idx in sorted(grouped):
        clusters[find(idx)].append(idx)
    return list(clusters.values())


def merge_topic_groups(
    items: list[ContentItem],
    groups: object,
    *,
    log: Callable[[str], None] | None = None,
) -> list[ContentItem]:
    """Merge into the highest-scored item in place; ties keep the earlier item."""
    dropped: set[int] = set()
    for members in topic_clusters(groups, len(items)):
        primary_idx = max(members, key=lambda idx: score_of(items[idx], float("-inf")))
        primary = items[primary_idx]
        for dup_idx in members:
            if dup_idx == primary_idx:
                continue
            dup = items[dup_idx]
            merge_content(primary, dup)
            if log is not None:
                log(
                    f"   [dim]dedup: keep [{primary_idx}] {primary.title}[/dim]\n"
                    f"   [dim]       drop [{dup_idx}] {dup.title}[/dim]"
                )
            dropped.add(dup_idx)

    return [item for i, item in enumerate(items) if i not in dropped]
