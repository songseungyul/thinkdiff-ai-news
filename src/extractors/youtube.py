"""Read the uploader's description from a YouTube watch page."""

import json
import logging
import re
from typing import Optional
from urllib.parse import urlsplit

import httpx

from .trafilatura import ARTICLE_HEADERS, MAX_ARTICLE_BYTES
from ..common.url_security import ResponseTooLargeError, UnsafeURLError, safe_request

logger = logging.getLogger(__name__)

_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
_DESCRIPTION = re.compile(r'"shortDescription":("(?:\\.|[^"\\])*")')
# Tells the model what it is reading, so it does not describe unseen footage.
DESCRIPTION_LABEL = "[Video description written by the uploader; the video itself was not transcribed]"


def is_youtube_video(url: str) -> bool:
    return (urlsplit(url).hostname or "") in _HOSTS


async def extract_description(url: str, client: httpx.AsyncClient) -> Optional[str]:
    """Return the video description, or None when there is none to read."""
    try:
        response = await safe_request(
            client, "GET", url, headers=ARTICLE_HEADERS, max_bytes=MAX_ARTICLE_BYTES
        )
        response.raise_for_status()
        match = _DESCRIPTION.search(response.text)
        return (json.loads(match[1]).strip() or None) if match else None
    except (httpx.HTTPError, UnsafeURLError, ResponseTooLargeError, ValueError) as exc:
        logger.warning("Failed to read YouTube description %s: %s", url, exc)
        return None
