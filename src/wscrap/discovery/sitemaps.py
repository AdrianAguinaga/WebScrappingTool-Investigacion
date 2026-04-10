"""Sitemap crawler — handles sitemap index recursion."""
from __future__ import annotations

from typing import Iterable
from urllib.parse import urlparse

from wscrap.config import get_settings, load_topic_config
from wscrap.discovery.base import DiscoverySource
from wscrap.models import UrlRecord
from wscrap.utils.logging import get_logger

log = get_logger(__name__)


class SitemapSource(DiscoverySource):
    name = "sitemap"

    def discover(self) -> Iterable[UrlRecord]:
        try:
            # ultimate-sitemap-parser is the robust option; fall back gracefully.
            from usp.tree import sitemap_tree_for_homepage  # type: ignore
        except Exception:
            log.warning(
                "ultimate_sitemap_parser_missing",
                hint="pip install ultimate-sitemap-parser",
            )
            return

        cap = get_settings().max_urls_per_source
        for entry in load_topic_config("sitemaps.yaml", self.topic):
            homepage = self._as_homepage(entry)
            log.info("sitemap_scan", homepage=homepage)
            try:
                tree = sitemap_tree_for_homepage(homepage)
            except Exception as e:
                log.warning("sitemap_scan_failed", homepage=homepage, err=str(e))
                continue
            count = 0
            for page in tree.all_pages():
                rec = self.make_record(page.url)
                if not rec:
                    continue
                yield rec
                count += 1
                if count >= cap:
                    break

    @staticmethod
    def _as_homepage(entry: str) -> str:
        """Accepts either a full sitemap URL or a bare domain; returns the homepage."""
        p = urlparse(entry if "://" in entry else f"https://{entry}")
        return f"{p.scheme}://{p.netloc}/"
