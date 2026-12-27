from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from src.ai.enricher import ContentEnricher
from src.ai.summarizer import DailySummarizer
from src.common import dates
from src.extractors import google_news
from src.extractors.google_news import is_google_news_article, resolve_article_url
from src.extractors.youtube import DESCRIPTION_LABEL, extract_description
from src.models import (
    ClassificationResult, ContentAnalysis, ContentItem, ProcessingResult, SourceType,
)
from src.processing import ProfileRegistry
from src.processing.deduplication import merge_content

LINK = "https://news.google.com/rss/articles/CBMi-abc_1?oc=5"
ARTICLE = "https://publisher.example/news?a=1&wr_id=2"
PAGE = '<c-wiz data-n-a-sg="sig" data-n-a-ts="123"></c-wiz>'


def batch_response(url: object) -> str:
    rows = [["wrb.fr", "Fbv4je", json.dumps(["garturlres", url, 1])], ["di", 5]]
    return ")]}'\n\n" + json.dumps(rows)


def resolve(handler, link: str = LINK) -> str | None:
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await resolve_article_url(link, client)
    return asyncio.run(run())


def test_resolves_the_publisher_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            assert request.url.path == "/articles/CBMi-abc_1"
            return httpx.Response(200, text=PAGE)
        assert b"CBMi-abc_1" in request.content
        return httpx.Response(200, text=batch_response(ARTICLE))

    assert resolve(handler) == ARTICLE


@pytest.mark.parametrize("page,batch", [
    (httpx.Response(503), None),
    (httpx.Response(200, text="consent page"), None),
    (httpx.Response(200, text=PAGE), httpx.Response(500)),
    (httpx.Response(200, text=PAGE), httpx.Response(200, text="unexpected")),
    (httpx.Response(200, text=PAGE), httpx.Response(200, text=")]}'\n\n[]")),
    (httpx.Response(200, text=PAGE), httpx.Response(200, text=batch_response("javascript:alert(1)"))),
    (httpx.Response(200, text=PAGE), httpx.Response(200, text=batch_response(None))),
])
def test_unresolvable_links_return_none(page, batch) -> None:
    assert resolve(lambda request: page if request.method == "GET" else batch) is None


def test_rate_limit_is_reported_to_the_caller() -> None:
    with pytest.raises(google_news.GoogleNewsRateLimitError):
        resolve(lambda request: httpx.Response(429))


@pytest.mark.parametrize("url,expected", [
    (LINK, True),
    ("https://news.google.com/articles/CBMi", True),
    ("https://news.google.com/rss/search?q=x", False),
    ("https://example.com/rss/articles/CBMi", False),
])
def test_recognizes_google_news_articles(url, expected) -> None:
    assert is_google_news_article(url) is expected


def test_reads_the_escaped_youtube_description(monkeypatch) -> None:
    html = '{"shortDescription":"첫 줄\\n\\"인용\\" \\u0026 끝","x":"y"}'

    async def fake_request(client, method, url, **kwargs):
        return httpx.Response(200, text=html, request=httpx.Request(method, url))

    monkeypatch.setattr("src.extractors.youtube.safe_request", fake_request)
    assert asyncio.run(extract_description("https://www.youtube.com/watch?v=1", None)) == '첫 줄\n"인용" & 끝'


def make_item(key: str, url: str | None = None) -> ContentItem:
    return ContentItem(
        id=f"rss:google:{key}", source_type=SourceType.RSS, title=key, content="headline",
        url=url or f"https://news.google.com/rss/articles/{key}?oc=5",
        published_at=datetime(2026, 4, 24, tzinfo=timezone.utc),
        processing=ProcessingResult(
            classification=ClassificationResult(profile="medical-ai", method="source_override"),
            analysis=ContentAnalysis(score=8.0, reason="r", summary="s", tags=[]),
        ),
    )


def read(monkeypatch, items, articles: dict[str, tuple[str | None, str | None]]):
    """Read items' articles; ``articles`` maps a headline to its (URL, text)."""
    texts = {url: text for url, text in articles.values() if url}
    looked_up = []

    async def fake_resolve(link, client):
        key = link.split("/articles/")[1].split("?")[0]
        looked_up.append(key)
        if key not in articles:
            raise google_news.GoogleNewsRateLimitError
        return articles[key][0]

    async def fake_text(url, client):
        return texts[url]

    monkeypatch.setattr(google_news, "resolve_article_url", fake_resolve)
    monkeypatch.setattr(google_news, "extract_description", fake_text)
    counts = asyncio.run(google_news.read_google_news_articles(items, None, SimpleNamespace(extract=fake_text)))
    return counts, looked_up


def test_articles_replace_headlines_and_unreadable_ones_are_marked(monkeypatch) -> None:
    body, video = "본문 " * 60, "https://www.youtube.com/watch?v=1"
    items = [make_item(key) for key in ("good", "video", "unresolved", "short")]
    items.append(make_item("other", "https://example.com/story"))

    counts, looked_up = read(monkeypatch, items, {
        "good": (ARTICLE, body),
        "video": (video, body),
        "unresolved": (None, None),
        "short": ("https://publisher.example/short", "error page"),
    })

    assert counts == (2, 4)
    assert looked_up == ["good", "video", "unresolved", "short"]
    good, watched, unresolved, short, other = items
    assert (str(good.url), good.content) == (ARTICLE, body)
    assert (str(watched.url), watched.content) == (video, f"{DESCRIPTION_LABEL}\n{body}")
    assert str(unresolved.url).startswith("https://news.google.com/")
    assert str(short.url) == "https://publisher.example/short"
    assert [bool(item.metadata.get(google_news.HEADLINE_ONLY_KEY)) for item in items] == [
        False, False, True, True, False,
    ]
    assert other.content == "headline"


@pytest.mark.parametrize("text,url,headline_only", [
    ("Full story. " * 20, "https://example.com/story", False),
    ("Teaser", "https://example.com/story", True),
    ("Google News stub. " * 20, LINK, True),
])
def test_an_unreadable_headline_keeps_the_article_of_a_merged_duplicate(
    monkeypatch, text, url, headline_only
) -> None:
    item, duplicate = make_item("unresolved"), make_item("copy", url)
    duplicate.content = text
    merge_content(item, duplicate)

    read(monkeypatch, [item], {"unresolved": (None, None)})

    assert item.metadata.get(google_news.HEADLINE_ONLY_KEY, False) is headline_only
    assert text.strip() in item.content


def test_rate_limit_stops_further_lookups(monkeypatch) -> None:
    items = [make_item(key) for key in ("first", "blocked", "later")]
    counts, looked_up = read(monkeypatch, items, {"first": (ARTICLE, "x" * 200)})

    assert counts == (1, 3)
    assert looked_up == ["first", "blocked"]
    assert all(item.metadata[google_news.HEADLINE_ONLY_KEY] for item in items[1:])


def test_headline_only_items_are_published_without_calling_the_model() -> None:
    item = make_item("식약처, 새 의료 AI 허가")
    item.metadata[google_news.HEADLINE_ONLY_KEY] = True
    client = SimpleNamespace(complete=AsyncMock(side_effect=AssertionError("model must not be called")))
    profiles = ProfileRegistry.load(Path(__file__).resolve().parents[1] / "profiles", "tech-news")

    result = asyncio.run(ContentEnricher(client, profiles, ["ko", "fr"]).enrich_batch([item]))

    assert result.succeeded_ids == [item.id]
    client.complete.assert_not_awaited()
    artifact = item.processing.artifacts["ko"]
    assert artifact.title == item.title
    assert [(block.id, block.primary) for block in artifact.blocks] == [("summary", True)]
    assert "제목만 확인된 기사" in artifact.blocks[0].content
    assert item.processing.artifacts["fr"].blocks[0].content.startswith("Headline only")
    markdown = asyncio.run(DailySummarizer().generate_summary([item], "2026-12-26", 1, language="ko"))
    assert markdown.count("제목만 확인된 기사") == 1


def test_digest_date_is_local_not_utc(monkeypatch) -> None:
    """A 07:00 run in Seoul belongs to that day, not to the previous UTC day."""
    seoul = timezone(timedelta(hours=9))

    class MorningInSeoul(datetime):
        @classmethod
        def now(cls, tz=None):
            moment = datetime(2026, 12, 26, 22, 0, tzinfo=timezone.utc)
            return cls.fromtimestamp(moment.timestamp(), tz or seoul)

        def astimezone(self, tz=None):
            return super().astimezone(tz or seoul)

    monkeypatch.setattr(dates, "datetime", MorningInSeoul)
    assert dates.digest_today() == date(2026, 12, 27)


def test_digest_shows_article_times_in_the_local_zone(monkeypatch) -> None:
    seoul = timezone(timedelta(hours=9))
    monkeypatch.setattr("src.ai.summarizer.local_time", lambda moment: moment.astimezone(seoul))
    item = make_item("story")
    item.published_at = datetime(2026, 12, 25, 21, 30, tzinfo=timezone.utc)

    markdown = asyncio.run(DailySummarizer().generate_summary([item], "2026-12-26", 1, language="ko"))

    assert "12월 26일 06:30" in markdown


def test_local_time_uses_the_machine_zone() -> None:
    moment = datetime(2026, 12, 25, 21, 30, tzinfo=timezone.utc)
    local = dates.local_time(moment)

    assert local == moment
    assert local.utcoffset() == datetime.fromtimestamp(moment.timestamp()).astimezone().utcoffset()
