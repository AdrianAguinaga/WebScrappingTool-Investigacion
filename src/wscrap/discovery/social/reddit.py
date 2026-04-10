"""Reddit discovery via public .json endpoints (no auth, needs distinct UA)."""
from __future__ import annotations

import os
from typing import Iterable

import httpx

from wscrap.config import get_settings, load_social_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)


class RedditSource(DiscoverySource):
    name = "reddit"

    def discover(self) -> Iterable[UrlRecord]:
        cfg = load_social_config(self.topic).get("reddit", {})
        subs: list[str] = cfg.get("subreddits", [])
        listings: list[str] = cfg.get("listings", ["hot"])
        limit: int = int(cfg.get("limit", 50))
        if not subs:
            return

        ua = os.getenv("REDDIT_USER_AGENT") or get_settings().user_agent
        with httpx.Client(
            headers={"User-Agent": ua},
            timeout=get_settings().request_timeout,
        ) as client:
            for sub in subs:
                for listing in listings:
                    url = f"https://www.reddit.com/r/{sub}/{listing}.json?limit={limit}"
                    try:
                        r = client.get(url)
                        r.raise_for_status()
                        data = r.json()
                    except Exception as e:
                        log.warning("reddit_fetch_failed", sub=sub, err=str(e))
                        continue
                    for child in data.get("data", {}).get("children", []):
                        post = child.get("data", {})
                        # Prefer the *external* link if the post is a link, else the permalink.
                        ext = post.get("url_overridden_by_dest") or post.get("url")
                        permalink = post.get("permalink")
                        target = ext if ext and not ext.startswith("https://www.reddit.com") else None
                        if target is None and permalink:
                            target = f"https://www.reddit.com{permalink}"
                        if target:
                            rec = self.make_record(target)
                            if rec:
                                yield rec
