"""RSS/Atom feed reader."""
from __future__ import annotations

from typing import Iterable

import feedparser

from wscrap.config import get_settings, load_topic_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)


class FeedSource(DiscoverySource):
    name = "rss"

    def discover(self) -> Iterable[UrlRecord]:
        cap = get_settings().max_urls_per_source
        count = 0
        for feed_url in load_topic_config("feeds.yaml", self.topic):
            try:
                parsed = feedparser.parse(feed_url)
            except Exception as e:
                log.warning("feed_parse_failed", url=feed_url, err=str(e))
                continue
            for entry in parsed.entries:
                link = entry.get("link")
                if not link:
                    continue
                rec = self.make_record(link)
                if rec:
                    yield rec
                    count += 1
                    if count >= cap:
                        return
