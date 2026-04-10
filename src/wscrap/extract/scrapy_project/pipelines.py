"""Scrapy item pipeline:

1. Runs Trafilatura on the fetched HTML.
2. On success  -> writes JSONL and marks url status=ok (layer=2) in SQLite.
3. On failure -> marks url status=needs_fallback so Layer 3 can retry.
"""
from __future__ import annotations

from datetime import datetime, timezone

from wscrap.config import get_settings
from wscrap.extract.trafilatura_extract import extract_from_html
from wscrap.storage.db import Db
from wscrap.storage.jsonl import JsonlWriter
from wscrap.utils.logging import get_logger

log = get_logger("scrapy.pipeline")


class ExtractionPipeline:
    def __init__(self) -> None:
        s = get_settings()
        self.db = Db(s.sqlite_file)
        self.run_id: str = ""
        self.writer: JsonlWriter | None = None

    @classmethod
    def from_crawler(cls, crawler):
        p = cls()
        p.run_id = crawler.settings.get("WSCRAP_RUN_ID") or datetime.now(
            timezone.utc
        ).strftime("extract-%Y%m%d-%H%M%S")
        p.writer = JsonlWriter(get_settings().jsonl_path, p.run_id)
        return p

    def process_item(self, item, spider):
        url: str = item["url"]
        html: str = item.get("html") or ""
        topic: str = item.get("topic") or ""
        source: str = item.get("source") or ""

        result = extract_from_html(html, url)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        if not result.ok or not result.data:
            self.db.mark_status(
                url, "needs_fallback",
                error=f"layer2:{result.reason}",
            )
            log.info("layer2_fallback_queued", url=url, reason=result.reason)
            return item

        doc = {
            **result.data,
            "source": source,
            "topic": topic,
            "layer": 2,
            "fetched_at": now,
        }
        assert self.writer is not None
        self.writer.write(doc)
        self.db.mark_status(
            url, "ok",
            layer=2,
            content_hash=doc["hash"],
            fetched_at=now,
        )
        log.info("layer2_ok", url=url, words=doc["word_count"])
        return item
