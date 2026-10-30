from datetime import timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from typing import Any

import feedparser
import httpx

from database.models import Article


FEED_URL = (
    "https://techcrunch.com/category/"
    "artificial-intelligence/feed/"
)
SOURCE_NAME = "TechCrunch AI"
USER_AGENT = "TelegramAINewsBot/0.1 (RSS reader)"


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str):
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


def _parse_date(value: Any):
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        parsed = parsedate_to_datetime(value.strip())
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError, OverflowError):
        return None


def fetch_articles(limit: int = 30) -> list[Article]:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    try:
        response = httpx.get(
            FEED_URL,
            headers={"User-Agent": USER_AGENT},
            timeout=20.0,
            follow_redirects=True,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Failed to fetch TechCrunch AI RSS: {exc}"
        ) from exc

    feed = feedparser.parse(response.content)

    if feed.bozo and not feed.entries:
        raise RuntimeError(
            "TechCrunch returned an unreadable RSS feed: "
            f"{feed.bozo_exception}"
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
            entry.get("published") or entry.get("updated")
        )

        content = None
        content_items = entry.get("content") or []

        if content_items:
            content = _plain_text(content_items[0].get("value"))

        if not content:
            content = _plain_text(entry.get("summary"))

        articles.append(
            Article(
                title=unescape(title),
                source=SOURCE_NAME,
                url=url,
                published_at=published_at,
                content=content,
                summary=content,
                topics=["AI", "artificial intelligence", "technology"],
            )
        )

        if len(articles) >= limit:
            break

    return articles
