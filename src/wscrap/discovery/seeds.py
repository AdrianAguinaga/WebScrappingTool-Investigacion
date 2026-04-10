"""Seed list loader — reads config/seeds/<topic>.yaml."""
from __future__ import annotations

from typing import Iterable

from wscrap.config import load_seeds
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord


class SeedSource(DiscoverySource):
    name = "seed"

    def discover(self) -> Iterable[UrlRecord]:
        for url in load_seeds(self.topic):
            rec = self.make_record(url)
            if rec:
                yield rec
