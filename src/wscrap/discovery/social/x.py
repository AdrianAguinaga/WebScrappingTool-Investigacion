"""X (Twitter) discovery — STUB.

X's free API tier does not allow search. Accessing content requires a paid
bearer token (Basic or Pro) and you must comply with the X Developer Agreement
and TOS. This file documents the shape of the adapter but refuses to run
unless TWITTER_BEARER is present.
"""
from __future__ import annotations

import os
from typing import Iterable

from wscrap.config import load_social_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)


class XSource(DiscoverySource):
    name = "x"

    def discover(self) -> Iterable[UrlRecord]:
        bearer = os.getenv("TWITTER_BEARER")
        cfg = load_social_config(self.topic).get("x", {})
        queries: list[str] = cfg.get("queries", [])
        if not bearer or not queries:
            log.info(
                "x_source_skipped",
                reason="missing TWITTER_BEARER or empty queries",
            )
            return
        # Left as a stub on purpose. Implement /2/tweets/search/recent here
        # with proper pagination and rate-limit handling if/when you enable it.
        log.warning("x_source_not_implemented", hint="fill in /2/tweets/search/recent call")
        return
        yield  # pragma: no cover
