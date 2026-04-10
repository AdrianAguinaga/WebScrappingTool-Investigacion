"""Mastodon discovery via public hashtag timelines."""
from __future__ import annotations

import os
import re
from typing import Iterable

import httpx

from wscrap.config import get_settings, load_social_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)

_HREF = re.compile(r'href="(https?://[^"]+)"')


class MastodonSource(DiscoverySource):
    name = "mastodon"

    def discover(self) -> Iterable[UrlRecord]:
        cfg = load_social_config(self.topic).get("mastodon", {})
        tags: list[str] = cfg.get("tags", [])
        limit: int = int(cfg.get("limit", 40))
        if not tags:
            return
        instance = os.getenv("MASTODON_INSTANCE", "https://mastodon.social").rstrip("/")
        s = get_settings()
        with httpx.Client(
            headers={"User-Agent": s.user_agent}, timeout=s.request_timeout
        ) as client:
            for tag in tags:
                try:
                    r = client.get(
                        f"{instance}/api/v1/timelines/tag/{tag}",
                        params={"limit": min(limit, 40)},
                    )
                    r.raise_for_status()
                    statuses = r.json()
                except Exception as e:
                    log.warning("mastodon_fetch_failed", tag=tag, err=str(e))
                    continue
                for status in statuses:
                    # Yield both the status URL itself and any external links in its content.
                    status_url = status.get("url")
                    if status_url:
                        rec = self.make_record(status_url)
                        if rec:
                            yield rec
                    content = status.get("content") or ""
                    for link in _HREF.findall(content):
                        if "/tags/" in link or instance in link:
                            continue
                        rec = self.make_record(link)
                        if rec:
                            yield rec
