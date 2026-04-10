"""Pure helper: HTML bytes/str -> extracted Document-ish dict.

Shared by Layer 2 (Scrapy pipeline) and Layer 3 (Playwright fallback).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import trafilatura

from wscrap.config import get_settings
from wscrap.utils.hashing import content_hash
from wscrap.utils.urls import canonicalize


@dataclass
class ExtractResult:
    ok: bool
    reason: str | None = None         # why it failed (empty/short/error)
    data: dict[str, Any] | None = None


def extract_from_html(html: str | bytes, url: str) -> ExtractResult:
    """Run Trafilatura on a page. Return an ExtractResult.

    `ok=False` means the caller should send the URL to the Layer 3 fallback.
    """
    s = get_settings()
    if not html:
        return ExtractResult(ok=False, reason="empty_html")

    try:
        raw = trafilatura.extract(
            html,
            url=url,
            output_format="json",
            with_metadata=True,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
    except Exception as e:
        return ExtractResult(ok=False, reason=f"trafilatura_error:{e}")

    if not raw:
        return ExtractResult(ok=False, reason="no_extract")

    try:
        meta = json.loads(raw)
    except Exception:
        return ExtractResult(ok=False, reason="bad_json")

    text: str = (meta.get("text") or "").strip()
    if len(text) < s.min_text_chars:
        return ExtractResult(ok=False, reason="short_text")
    word_count = len(text.split())
    if word_count < s.min_word_count:
        return ExtractResult(ok=False, reason="few_words")

    doc = {
        "url": url,
        "canonical_url": canonicalize(url),
        "title": meta.get("title"),
        "author": meta.get("author"),
        "published": meta.get("date"),
        "lang": meta.get("language"),
        "text": text,
        "word_count": word_count,
        "hash": content_hash(text),
    }
    return ExtractResult(ok=True, data=doc)
