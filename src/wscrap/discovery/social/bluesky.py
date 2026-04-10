"""Bluesky discovery via public searchPosts endpoint (no auth for read)."""
from __future__ import annotations

import re
from typing import Iterable

import httpx

from wscrap.config import get_settings, load_social_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)

_URL = re.compile(r"https?://\S+")


class BlueskySource(DiscoverySource):
    name = "bluesky"

    def discover(self) -> Iterable[UrlRecord]:
        cfg = load_social_config(self.topic).get("bluesky", {})
        queries: list[str] = cfg.get("queries", [])
        limit: int = int(cfg.get("limit", 40))
        if not queries:
            return
        s = get_settings()
        endpoint = "https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts"
        with httpx.Client(
            headers={"User-Agent": s.user_agent}, timeout=s.request_timeout
        ) as client:
            for q in queries:
                try:
                    r = client.get(endpoint, params={"q": q, "limit": min(limit, 100)})
                    r.raise_for_status()
                    posts = r.json().get("posts", [])
                except Exception as e:
                    log.warning("bluesky_fetch_failed", query=q, err=str(e))
                    continue
                for post in posts:
                    record = post.get("record", {})
                    text = record.get("text") or ""
                    for link in _URL.findall(text):
                        link = link.rstrip(").,;")
                        rec = self.make_record(link)
                        if rec:
                            yield rec
