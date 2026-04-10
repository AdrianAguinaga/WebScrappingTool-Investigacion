"""Abstract base for all Layer 1 sources."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable

from wscrap.models import UrlRecord
from wscrap.utils.urls import canonicalize, domain_of, is_valid_http_url


class DiscoverySource(ABC):
    name: str = "base"

    def __init__(self, topic: str):
        self.topic = topic

    @abstractmethod
    def discover(self) -> Iterable[UrlRecord]:
        """Yield UrlRecord instances for this topic."""

    def make_record(self, url: str) -> UrlRecord | None:
        url = url.strip()
        if not is_valid_http_url(url):
            return None
        canon = canonicalize(url)
        return UrlRecord(
            url=canon,
            original_url=url,
            domain=domain_of(canon),
            source=self.name,
            topic=self.topic,
        )
