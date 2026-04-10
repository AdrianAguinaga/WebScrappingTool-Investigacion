"""Shared data models. Keep minimal and JSON-serializable."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class UrlRecord:
    """A URL discovered by Layer 1, queued for extraction."""
    url: str                       # canonical
    original_url: str
    domain: str
    source: str                    # sitemap|rss|search|seed|reddit|mastodon|bluesky|x
    topic: str
    status: str = "pending"        # pending|ok|needs_fallback|failed|skipped
    discovered_at: str = field(default_factory=_now_iso)

    def to_row(self) -> tuple:
        return (
            self.url, self.original_url, self.domain, self.source,
            self.topic, self.status, self.discovered_at,
        )


@dataclass
class Document:
    """A successfully extracted document (Layer 2 or Layer 3 output)."""
    url: str
    canonical_url: str
    title: str | None
    author: str | None
    published: str | None
    lang: str | None
    text: str
    word_count: int
    source: str
    topic: str
    layer: int                     # 2 or 3
    hash: str
    fetched_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
