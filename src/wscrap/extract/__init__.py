"""Layer 2 — fast HTTP + Trafilatura extraction."""
from .trafilatura_extract import ExtractResult, extract_from_html

__all__ = ["ExtractResult", "extract_from_html"]
