
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Article:
    title: str
    source: str
    url: str
    published_at: datetime | None = None
    content: str | None = None
    summary: str | None = None
    topics: list[str] = field(default_factory=list)
    content_hash: str | None = None
