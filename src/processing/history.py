"""Small, read-only BM25 search over Horizon's Markdown digests."""

import asyncio
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
import html
import logging
import math
from pathlib import Path
import re
from typing import Any
from urllib.parse import urldefrag

from ..ai.localization import is_headline_only_note
from ..common.dates import digest_today
from ..common.links import encode_digest_url

logger = logging.getLogger(__name__)

_FILENAME = re.compile(r"^horizon-(\d{4}-\d{2}-\d{2})(?:-.*)?\.md$")
# Older digests use H2 for news; Profile-grouped digests use H3.
_ITEM = re.compile(
    r"^#{2,3} \[((?:\\.|[^\\\]])+)\]\((https?://\S+)\)[^\n]*\n",
    re.MULTILINE,
)
_TAGS = re.compile(r"^\*\*(?:Tags|标签|태그)\*\*[:：]\s*(.*)$", re.MULTILINE)
_SOURCE_LINE = re.compile(r"[a-z_]+ · [^\n]*")
# What follows the content blocks: references, then a label with its colon outside the bold.
_AFTER_BLOCKS = re.compile(r"^(?:<details>|\*\*[^*\n]+\*\*[:：])", re.MULTILINE)
# A block's bold lead-in, e.g. **「배경」** or **Background:**
# (U+2069 ends a left-to-right title in a right-to-left digest).
_BLOCK_LEAD = re.compile(r"^\*\*(?:「.*?」|[^*\n]*[:.?!؟؛…]\u2069?)\*\*\s*", re.MULTILINE)
_SENTENCE_END = re.compile(r"[.!?؟…](?=\s)|[。！？]")
_SUMMARY_CHARS = 500
_BLOCKS_CHARS = 1000  # a whole story, not a summary of one
_WORDS = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*[+#]*|[\u3400-\u9fff]+|[\uac00-\ud7a3]+")
_STOP_WORDS = set("a an and are as at be by for from in is it of on or the to was with".split())
# Korean particles and verb endings, as the bigrams (or lone syllables) they produce.
_STOP_WORDS |= set(
    "은 는 이 가 을 를 의 에 로 와 과 도 으로 에서 에게 부터 까지 습니 니다 했습 됩니 합니 입니 있습 었습 "
    "하는 하고 하며 하여 되는 위한 위해 통해 대한 대해".split()
)


def _plain_text(text: str) -> str:
    text = re.sub(r"\\([\\`*_{}\[\]<>()#+!|.-])", r"\1", text)
    return html.unescape(text).replace("`", "").strip()


def _tokenize(text: str) -> list[str]:
    """Use Latin words and overlapping Chinese or Korean bigrams, without a segmenter."""
    terms = []
    for word in _WORDS.findall(text.casefold()):
        if len(word) > 1 and ("\u3400" <= word[0] <= "\u9fff" or "\uac00" <= word[0] <= "\ud7a3"):
            bigrams = (word[index:index + 2] for index in range(len(word) - 1))
            terms.extend(bigram for bigram in bigrams if bigram not in _STOP_WORDS)
        elif word not in _STOP_WORDS:
            terms.append(word)
    return terms


def _block_texts(body: str) -> list[str]:
    """Return the block contents of a story that opens with its source line, not a summary.

    Profiles without a primary block, such as tech-blog, publish all of their
    content as titled blocks.
    """
    source_line = _SOURCE_LINE.match(body)
    if not source_line:
        return []
    blocks = _AFTER_BLOCKS.split(body[source_line.end():], maxsplit=1)[0]
    texts = (" ".join(_plain_text(text).split()) for text in _BLOCK_LEAD.split(blocks))
    return [text for text in texts if text]


def _shorten_blocks(texts: list[str], limit: int = _BLOCKS_CHARS) -> str:
    """Fit a story into the limit without losing its last block, the conclusion."""
    full = " ".join(texts)
    if len(full) <= limit:
        return full
    *earlier, last = texts
    room = limit - len(last) - len(" … ")
    if not earlier or room <= 0:
        return last[:limit]
    head = " ".join(earlier)[:room]
    ends = [match.end() for match in _SENTENCE_END.finditer(head)]
    return f"{head[:ends[-1]] if ends else head} … {last}"


def _url_key(url: str) -> str:
    # Digest links are percent-encoded by the renderer; item URLs may not be.
    return encode_digest_url(urldefrag(url)[0]).rstrip("/")


@dataclass(frozen=True)
class HistoryEntry:
    title: str
    url: str
    summary: str
    digest_date: date
    filename: str
    terms: Counter[str]


def _read_entries(directory: Path) -> list[HistoryEntry]:
    entries = []
    for path in sorted(directory.glob("horizon-*.md")):
        filename = _FILENAME.fullmatch(path.name)
        if not filename:
            continue
        try:
            digest_date = date.fromisoformat(filename[1])
        except ValueError:
            continue
        try:
            markdown = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            logger.warning("Could not read history file %s: %s", path.name, exc)
            continue

        headings = list(_ITEM.finditer(markdown))
        for index, heading in enumerate(headings):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(markdown)
            body = markdown[heading.end():end].split("\n---", 1)[0].strip()
            summary = re.split(r"\n\s*\n", body, maxsplit=1)[0]
            # Only the leading main summary is evidence. Exclude background,
            # previous history callbacks, comments, and reference lists.
            # Without a main summary, the blocks are the story itself.
            if summary.startswith(("#", "<", "*")) or _SOURCE_LINE.match(summary):
                blocks = _block_texts(body)
                summary, excerpt = " ".join(blocks), _shorten_blocks(blocks)
            else:
                summary = _plain_text(summary)
                excerpt = summary[:_SUMMARY_CHARS]
            title, url = _plain_text(heading[1]), html.unescape(heading[2])
            if is_headline_only_note(summary):
                # Given only an earlier headline, the model guesses what the story said.
                continue
            tags = " ".join(_TAGS.findall(body))
            terms = Counter(_tokenize(f"{title} {title} {summary} {tags}"))
            entries.append(HistoryEntry(title, url, excerpt, digest_date, path.name, terms))
    return entries


def _rank(entries: list[HistoryEntry], query: str) -> list[HistoryEntry]:
    """BM25 with k1=1.5, b=0.75; dates break equal-score ties."""
    terms = set(_tokenize(query))
    if not entries or not terms:
        return []
    lengths = [sum(entry.terms.values()) for entry in entries]
    average_length = sum(lengths) / len(entries) or 1
    idf = {}
    for term in terms:
        frequency = sum(term in entry.terms for entry in entries)
        idf[term] = math.log(1 + (len(entries) - frequency + 0.5) / (frequency + 0.5))

    scored = []
    for entry, length in zip(entries, lengths):
        score = 0.0
        normalization = 1.5 * (0.25 + 0.75 * length / average_length)
        for term in terms:
            frequency = entry.terms[term]
            score += idf[term] * frequency * 2.5 / (frequency + normalization)
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda pair: (pair[0], pair[1].digest_date), reverse=True)
    return [entry for _, entry in scored]


class HistorySearchTool:
    name = "history_search"

    def __init__(self, summaries_dir: Path | None = None):
        self.summaries_dir = summaries_dir
        self._entries: list[HistoryEntry] | None = None
        self._load_lock = asyncio.Lock()

    @staticmethod
    def validate_arguments(arguments: dict[str, Any]) -> None:
        query = arguments.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("history_search requires a non-empty query")
        days = arguments.get("days", 90)
        if type(days) is not int or not 1 <= days <= 365:
            raise ValueError("history_search days must be an integer from 1 to 365")

    async def execute(
        self,
        arguments: dict[str, Any],
        *,
        before: date | None = None,
        exclude_url: str = "",
    ) -> list[dict[str, str]]:
        self.validate_arguments(arguments)
        query = arguments["query"]
        days = arguments.get("days", 90)
        if self.summaries_dir is None:
            return []

        async with self._load_lock:
            if self._entries is None:
                self._entries = await asyncio.to_thread(_read_entries, self.summaries_dir)

        today = digest_today()
        before = min(before, today) if before else today
        since = before - timedelta(days=days)
        entries = [entry for entry in self._entries if since <= entry.digest_date < before]
        ranked = await asyncio.to_thread(_rank, entries, query)

        results = []
        seen = {_url_key(exclude_url)}
        for entry in ranked:
            key = _url_key(entry.url)
            if key in seen:
                continue
            seen.add(key)
            results.append({
                "title": f"{entry.digest_date.isoformat()} — {entry.title}",
                "digest_date": entry.digest_date.isoformat(),
                "url": entry.url,
                "text": (
                    f"Horizon archive: {entry.filename}. "
                    "Date is the digest date, not a verified event date.\n"
                    f"Archived summary: {entry.summary or entry.title}"
                ),
            })
            if len(results) == 3:
                break
        return results
