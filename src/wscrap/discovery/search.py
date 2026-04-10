"""Directed search via SearXNG (default) or Bing/Google CSE if API keys are set."""
from __future__ import annotations

import os
from typing import Iterable

import httpx

from wscrap.config import get_settings, load_topic_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)


class SearchSource(DiscoverySource):
    name = "search"

    def discover(self) -> Iterable[UrlRecord]:
        s = get_settings()
        queries = load_topic_config("searches.yaml", self.topic)
        if not queries:
            return
        provider = self._pick_provider()
        log.info("search_provider", provider=provider, queries=len(queries))
        with httpx.Client(
            headers={"User-Agent": s.user_agent}, timeout=s.request_timeout
        ) as client:
            for q in queries:
                try:
                    urls = self._run_query(client, provider, q)
                except Exception as e:
                    log.warning("search_failed", query=q, err=str(e))
                    continue
                for u in urls:
                    rec = self.make_record(u)
                    if rec:
                        yield rec

    # --- provider dispatch ---

    def _pick_provider(self) -> str:
        if os.getenv("BING_API_KEY"):
            return "bing"
        if os.getenv("GOOGLE_CSE_KEY") and os.getenv("GOOGLE_CSE_CX"):
            return "google_cse"
        return "searxng"

    def _run_query(self, client: httpx.Client, provider: str, query: str) -> list[str]:
        if provider == "searxng":
            return self._searxng(client, query)
        if provider == "bing":
            return self._bing(client, query)
        if provider == "google_cse":
            return self._google_cse(client, query)
        return []

    def _searxng(self, client: httpx.Client, query: str) -> list[str]:
        base = os.getenv("SEARXNG_URL", "https://searx.be").rstrip("/")
        r = client.get(
            f"{base}/search",
            params={"q": query, "format": "json", "safesearch": "0"},
        )
        r.raise_for_status()
        data = r.json()
        return [item["url"] for item in data.get("results", []) if item.get("url")]

    def _bing(self, client: httpx.Client, query: str) -> list[str]:
        key = os.environ["BING_API_KEY"]
        r = client.get(
            "https://api.bing.microsoft.com/v7.0/search",
            params={"q": query, "count": 20},
            headers={"Ocp-Apim-Subscription-Key": key},
        )
        r.raise_for_status()
        web = r.json().get("webPages", {}).get("value", [])
        return [item["url"] for item in web if item.get("url")]

    def _google_cse(self, client: httpx.Client, query: str) -> list[str]:
        r = client.get(
            "https://www.googleapis.com/customsearch/v1",
            params={
                "q": query,
                "key": os.environ["GOOGLE_CSE_KEY"],
                "cx": os.environ["GOOGLE_CSE_CX"],
                "num": 10,
            },
        )
        r.raise_for_status()
        return [item["link"] for item in r.json().get("items", []) if item.get("link")]
