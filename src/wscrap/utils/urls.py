"""URL normalization helpers."""
from __future__ import annotations

from urllib.parse import urlparse, urlunparse

import tldextract
from w3lib.url import canonicalize_url as _w3_canon


def canonicalize(url: str) -> str:
    """Return a canonical form: lowercased scheme/host, sorted query, no fragment."""
    try:
        canon = _w3_canon(url.strip())
    except Exception:
        canon = url.strip()
    p = urlparse(canon)
    # drop fragment
    return urlunparse(p._replace(fragment=""))


def domain_of(url: str) -> str:
    ext = tldextract.extract(url)
    return ".".join(part for part in [ext.domain, ext.suffix] if part)


def is_valid_http_url(url: str) -> bool:
    try:
        p = urlparse(url)
    except Exception:
        return False
    return p.scheme in ("http", "https") and bool(p.netloc)
