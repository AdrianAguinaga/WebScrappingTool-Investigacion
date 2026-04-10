"""Topic classification STUB — keyword-based tagger.

Replace with a real classifier (embeddings, LLM, etc.) in a later phase.
The keywords here reflect the initial research topic.
"""
from __future__ import annotations

TOPIC_KEYWORDS: dict[str, list[str]] = {
    "ai_accounting": [
        "artificial intelligence",
        "machine learning",
        "chatgpt",
        "llm",
        "generative ai",
        "inteligencia artificial",
        "ia",
        "accounting",
        "auditor",
        "audit",
        "cpa",
        "contabilidad",
        "contaduría",
        "auditoría",
    ],
}


def tag_topic(text: str, candidate_topics: list[str] | None = None) -> list[str]:
    """Return the topics whose keywords are present in `text` (case-insensitive)."""
    if not text:
        return []
    lower = text.lower()
    pool = candidate_topics or list(TOPIC_KEYWORDS.keys())
    hits: list[str] = []
    for topic in pool:
        kws = TOPIC_KEYWORDS.get(topic, [])
        if any(k in lower for k in kws):
            hits.append(topic)
    return hits
