
import json
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from database.models import Article


ARCHIVE_URL = "https://www.deeplearning.ai/the-batch/tag/the-batch"
BASE_URL = "https://www.deeplearning.ai"
SOURCE_NAME = "DeepLearning.AI"
USER_AGENT = "TelegramAINewsBot/0.1 (news reader)"
ISSUE_PATH_RE = re.compile(r"^/the-batch/issue-\d+/?$")


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.jsonld_blocks: list[str] = []
        self._in_jsonld = False
        self._current_jsonld = ""
        self._in_title = False
        self.title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        attrs = dict(attrs)

        if tag == "a":
            href = attrs.get("href")
            if href:
                self.links.append(href)

        if tag == "title":
            self._in_title = True

        if (
            tag == "script"
            and attrs.get("type") == "application/ld+json"
        ):
            self._in_jsonld = True
            self._current_jsonld = ""

    def handle_data(self, data: str):
        if self._in_title:
            self.title_parts.append(data.strip())

        if self._in_jsonld:
            self._current_jsonld += data

    def handle_endtag(self, tag: str):
        if tag == "title":
            self._in_title = False

        if tag == "script" and self._in_jsonld:
            self.jsonld_blocks.append(self._current_jsonld)
            self._current_jsonld = ""
            self._in_jsonld = False


def _official_issue_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "www.deeplearning.ai"
        and bool(ISSUE_PATH_RE.fullmatch(parsed.path))
    )


def _jsonld_articles(value: Any) -> list[dict[str, Any]]:
    """Extract NewsArticle objects from JSON-LD structures."""
    found: list[dict[str, Any]] = []

    if isinstance(value, list):
        for item in value:
            found.extend(_jsonld_articles(item))
    elif isinstance(value, dict):
        article_type = value.get("@type", [])
        if isinstance(article_type, str):
            article_type = [article_type]

        if any(
            item in {"NewsArticle", "Article", "BlogPosting"}
            for item in article_type
        ):
            found.append(value)

        if "@graph" in value:
            found.extend(_jsonld_articles(value["@graph"]))

    return found


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return parsed
    except ValueError:
        try:
            return parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None


def _get_article_metadata(
    client: httpx.Client,
    url: str,
) -> Article | None:
    response = client.get(url)
    response.raise_for_status()

    page = _PageParser()
    page.feed(response.text)

    for block in page.jsonld_blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue

        for item in _jsonld_articles(data):
            headline = (
                item.get("headline")
                or item.get("name")
                or ""
            ).strip()

            canonical_url = item.get("url") or url
            canonical_url = urljoin(url, canonical_url)

            # Only keep publisher-owned issue URLs.
            if not _official_issue_url(canonical_url):
                canonical_url = url

            if not headline:
                continue

            description = item.get("description")
            if isinstance(description, str):
                description = description.strip() or None
            else:
                description = None

            published_at = _parse_datetime(
                item.get("datePublished")
            )

            return Article(
                title=headline,
                source=SOURCE_NAME,
                url=canonical_url,
                published_at=published_at,
                content=description,
                summary=description,
                topics=["AI", "machine learning", "The Batch"],
            )

    return None


def fetch_articles(limit: int = 30) -> list[Article]:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    headers = {"User-Agent": USER_AGENT}
    timeout = httpx.Timeout(20.0, connect=10.0)

    try:
        with httpx.Client(
            headers=headers,
            timeout=timeout,
            follow_redirects=True,
        ) as client:
            archive_response = client.get(ARCHIVE_URL)
            archive_response.raise_for_status()

            archive = _PageParser()
            archive.feed(archive_response.text)

            issue_urls: list[str] = []
            seen_urls: set[str] = set()

            for href in archive.links:
                absolute_url = urljoin(ARCHIVE_URL, href)
                parsed = urlparse(absolute_url)
                normalized_url = (
                    f"https://www.deeplearning.ai{parsed.path}"
                )

                if (
                    _official_issue_url(normalized_url)
                    and normalized_url not in seen_urls
                ):
                    seen_urls.add(normalized_url)
                    issue_urls.append(normalized_url)

            articles: list[Article] = []

            for issue_url in issue_urls:
                if len(articles) >= limit:
                    break

                try:
                    article = _get_article_metadata(
                        client, issue_url
                    )
                except httpx.HTTPError as exc:
                    print(
                        f"Could not fetch {issue_url}: {exc}"
                    )
                    continue

                if article:
                    articles.append(article)

            return articles

    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Failed to fetch official DeepLearning.AI pages: {exc}"
        ) from exc
