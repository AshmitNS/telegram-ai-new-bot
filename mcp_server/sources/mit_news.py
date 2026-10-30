
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from time import struct_time
from typing import Any

import feedparser
import httpx

from database.models import Article


FEED_URL = "https://news.mit.edu/rss/topic/artificial-intelligence2"
SOURCE_NAME = "MIT News"


class _HTMLTextExtractor(HTMLParser):
    """Extract readable text from HTML snippets in RSS entries."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self.parts.append(text)


def _plain_text(value: str | None) -> str | None:
    if not value:
        return None

    parser = _HTMLTextExtractor()
    parser.feed(value)
    text = unescape(" ".join(parser.parts)).strip()
    return text or None


def _parse_date(value: Any) -> datetime | None:
    """Convert an RSS parsed date to a timezone-aware UTC datetime."""
    if not isinstance(value, struct_time):
        return None

    try:
        return datetime(*value[:6], tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def fetch_articles(limit: int = 30) -> list[Article]:
    """
    Fetch recent MIT News AI articles and normalize them into Article objects.

    This function does not write to the database.
    """
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    headers = {
        "User-Agent": "TelegramAINewsBot/0.1 (RSS reader)"
    }

    try:
        response = httpx.get(
            FEED_URL,
            headers=headers,
            timeout=20.0,
            follow_redirects=True,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Failed to fetch MIT News RSS: {exc}") from exc

    feed = feedparser.parse(response.content)

    if feed.bozo and not feed.entries:
        raise RuntimeError(
            f"MIT News returned an unreadable RSS feed: {feed.bozo_exception}"
        )

    articles: list[Article] = []
    seen_urls: set[str] = set()

    for entry in feed.entries:
        title = (entry.get("title") or "").strip()
        url = (entry.get("link") or "").strip()

        if not title or not url or url in seen_urls:
            continue

        seen_urls.add(url)

        published_at = _parse_date(
            entry.get("published_parsed")
            or entry.get("updated_parsed")
        )

        content = None
        content_items = entry.get("content") or []
        if content_items:
            content = _plain_text(content_items[0].get("value"))

        if not content:
            content = _plain_text(entry.get("summary"))

        articles.append(
            Article(
                title=title,
                source=SOURCE_NAME,
                url=url,
                published_at=published_at,
                content=content,
                topics=["AI", "research"],
            )
        )

        if len(articles) >= limit:
            break

    return articles
