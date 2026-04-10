"""Post-extraction text cleaning — minimal by design, extend as needed."""
from __future__ import annotations

import re

_MULTINL = re.compile(r"\n{3,}")
_WS = re.compile(r"[ \t]+")


def clean_text(text: str) -> str:
    if not text:
        return ""
    out = _WS.sub(" ", text)
    out = _MULTINL.sub("\n\n", out)
    return out.strip()
