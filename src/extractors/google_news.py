"""Read the articles behind Google News RSS links.

Google News feeds carry only a headline, and their links open a JavaScript
page instead of redirecting. That page holds a signature which Google's own
frontend exchanges for the article URL. The exchange is undocumented and
rate-limited (about 100 lookups in a burst get blocked), so only stories
already chosen for the digest are looked up, one at a time.
"""

import json
import logging
import re
from typing import Optional
from urllib.parse import urlsplit

import httpx
from pydantic import HttpUrl

from .base import BaseExtractor
from .trafilatura import ARTICLE_HEADERS
from .youtube import DESCRIPTION_LABEL, extract_description, is_youtube_video
from ..common.links import http_link
from ..models import ContentItem

logger = logging.getLogger(__name__)

GOOGLE_NEWS_HOST = "news.google.com"
# Set on items whose article could not be read; enrichment must not elaborate on them.
HEADLINE_ONLY_KEY = "headline_only"
# Set on Google News items that took over the text of a duplicate from another source.
MERGED_ARTICLE_KEY = "merged_article"
# Shorter text is an error page or a bare tag list, not something to summarize.
MIN_ARTICLE_CHARS = 100
_BATCH_URL = f"https://{GOOGLE_NEWS_HOST}/_/DotsSplashUi/data/batchexecute"
_ARTICLE_PATH = re.compile(r"^/(?:rss/)?articles/([\w-]+)$")
_SIGNATURE = re.compile(r'data-n-a-sg="([^"]+)"')
_TIMESTAMP = re.compile(r'data-n-a-ts="(\d+)"')


class GoogleNewsRateLimitError(Exception):
    """Google refused further lookups; more requests would prolong the block."""


def _article_id(url: str) -> Optional[str]:
    parsed = urlsplit(url)
    match = _ARTICLE_PATH.match(parsed.path) if parsed.hostname == GOOGLE_NEWS_HOST else None
    return match[1] if match else None


def is_google_news_article(url: str) -> bool:
    return _article_id(url) is not None


def _request_payload(article_id: str, timestamp: str, signature: str) -> str:
    context = [
        ["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
        "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0,
    ]
    inner = json.dumps(["garturlreq", context, article_id, int(timestamp), signature])
    return json.dumps([[["Fbv4je", inner]]])


def _parse_response(text: str) -> Optional[str]:
    # The JSON follows an anti-hijacking prefix and a blank line.
    rows = json.loads(text.split("\n\n", 1)[1])
    payload = next(row[2] for row in rows if row[0] == "wrb.fr")
    return http_link(json.loads(payload)[1])


async def resolve_article_url(url: str, client: httpx.AsyncClient) -> Optional[str]:
    """Return the publisher URL behind a Google News article link, or None.

    Raises:
        GoogleNewsRateLimitError: Google answered 429.
    """
    article_id = _article_id(url)
    if article_id is None:
        return None
    try:
        page = await client.get(
            f"https://{GOOGLE_NEWS_HOST}/articles/{article_id}",
            headers=ARTICLE_HEADERS,
            follow_redirects=True,
        )
        page.raise_for_status()
        signature, timestamp = _SIGNATURE.search(page.text), _TIMESTAMP.search(page.text)
        if not signature or not timestamp:
            logger.warning("Google News page has no article signature: %s", article_id)
            return None
        response = await client.post(
            _BATCH_URL,
            data={"f.req": _request_payload(article_id, timestamp[1], signature[1])},
            headers=ARTICLE_HEADERS,
        )
        response.raise_for_status()
        return _parse_response(response.text)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            raise GoogleNewsRateLimitError from exc
        logger.warning("Google News answered %d for %s", exc.response.status_code, article_id)
        return None
    except (httpx.HTTPError, ValueError, LookupError, TypeError, StopIteration) as exc:
        logger.warning("Could not resolve Google News article %s: %s", article_id, exc)
        return None


async def _read_article(
    url: str, client: httpx.AsyncClient, extractor: BaseExtractor
) -> Optional[str]:
    if is_youtube_video(url):
        text, label = await extract_description(url, client), f"{DESCRIPTION_LABEL}\n"
    else:
        text, label = await extractor.extract(url, client), ""
    return label + text if text and len(text) >= MIN_ARTICLE_CHARS else None


async def read_google_news_articles(
    items: list[ContentItem], client: httpx.AsyncClient, extractor: BaseExtractor
) -> tuple[int, int]:
    """Replace Google News headlines with their articles, in place.

    An item keeps its publisher URL even if the article is unreadable. Items
    left without an article are marked with HEADLINE_ONLY_KEY, unless a merged
    duplicate already supplied one.

    Returns:
        How many articles were read, and how many items linked to Google News.
    """
    pending = [item for item in items if is_google_news_article(str(item.url))]
    read, blocked = 0, False
    for item in pending:
        url = text = None
        if not blocked:
            try:
                url = await resolve_article_url(str(item.url), client)
            except GoogleNewsRateLimitError:
                logger.warning("Google News is rate-limiting lookups; keeping the remaining headlines")
                blocked = True
        if url:
            item.url = HttpUrl(url)
            text = await _read_article(url, client, extractor)
        if text:
            item.content = text
            read += 1
        elif not item.metadata.get(MERGED_ARTICLE_KEY):
            item.metadata[HEADLINE_ONLY_KEY] = True
    return read, len(pending)
