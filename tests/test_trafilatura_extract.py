from pathlib import Path

from wscrap.extract.trafilatura_extract import extract_from_html

FIXTURE = Path(__file__).parent / "fixtures" / "sample.html"


def test_extract_from_sample_html():
    html = FIXTURE.read_text(encoding="utf-8")
    result = extract_from_html(html, "https://example.com/article")
    assert result.ok, f"extract failed: {result.reason}"
    assert result.data is not None
    assert "artificial intelligence" in result.data["text"].lower()
    assert result.data["word_count"] >= 60
    assert result.data["hash"]


def test_extract_rejects_empty_html():
    result = extract_from_html("", "https://example.com/")
    assert not result.ok
    assert result.reason == "empty_html"


def test_extract_rejects_tiny_html():
    result = extract_from_html("<html><body>hi</body></html>", "https://example.com/")
    assert not result.ok
    assert result.reason in {"no_extract", "short_text", "few_words"}
