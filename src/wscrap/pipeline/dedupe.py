"""Dedupe helpers — URL canonical is enforced at insert time by SQLite PRIMARY KEY.
Here we add content-hash dedupe for near-duplicate articles.
"""
from __future__ import annotations

from pathlib import Path

from wscrap.storage.db import Db


def content_hash_duplicates(db_path: str | Path) -> dict[str, list[str]]:
    """Return {hash: [urls]} for hashes that appear in more than one URL."""
    db = Db(db_path)
    with db.cursor() as cur:
        cur.execute(
            """
            SELECT content_hash, GROUP_CONCAT(url, '|') AS urls, COUNT(*) AS n
            FROM urls
            WHERE content_hash IS NOT NULL
            GROUP BY content_hash
            HAVING n > 1
            """
        )
        return {row["content_hash"]: row["urls"].split("|") for row in cur.fetchall()}
