"""Spider that drains status='pending' URLs from the SQLite queue."""
from __future__ import annotations

import scrapy

from wscrap.config import get_settings
from wscrap.extract.scrapy_project.items import PageItem
from wscrap.storage.db import Db


class QueueSpider(scrapy.Spider):
    name = "queue"
    custom_settings = {"LOG_LEVEL": "INFO"}

    def __init__(self, topic: str | None = None, limit: int = 500, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.topic = topic
        self.limit = int(limit)
        self.db = Db(get_settings().sqlite_file)

    def start_requests(self):
        rows = self.db.claim_pending(self.topic, status="pending", limit=self.limit)
        self.logger.info(f"queue_spider: claimed {len(rows)} pending URLs")
        for row in rows:
            yield scrapy.Request(
                url=row["url"],
                callback=self.parse,
                errback=self.errback,
                dont_filter=True,
                meta={
                    "wscrap_source": row["source"],
                    "wscrap_topic": row["topic"],
                },
            )

    def parse(self, response):
        item = PageItem()
        item["url"] = response.url
        item["source"] = response.meta.get("wscrap_source")
        item["topic"] = response.meta.get("wscrap_topic")
        item["html"] = response.text
        item["status_code"] = response.status
        yield item

    def errback(self, failure):
        request = failure.request
        self.logger.warning(f"fetch_failed: {request.url} -> {failure.value!r}")
        # Mark for Layer 3 — Playwright may succeed where httpx failed.
        self.db.mark_status(
            request.url, "needs_fallback",
            error=f"layer2_fetch:{type(failure.value).__name__}",
        )
