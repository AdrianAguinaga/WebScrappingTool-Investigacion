"""SQLite state store: URL queue + run metadata.

Uses WAL mode for concurrent readers while the extractor writes.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

from wscrap.models import UrlRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS urls (
    url            TEXT PRIMARY KEY,
    original_url   TEXT NOT NULL,
    domain         TEXT NOT NULL,
    source         TEXT NOT NULL,
    topic          TEXT,
    status         TEXT NOT NULL DEFAULT 'pending',
    layer_used     INTEGER,
    attempts       INTEGER NOT NULL DEFAULT 0,
    last_error     TEXT,
    content_hash   TEXT,
    discovered_at  TEXT NOT NULL,
    fetched_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_urls_status ON urls(status);
CREATE INDEX IF NOT EXISTS idx_urls_topic  ON urls(topic);
CREATE INDEX IF NOT EXISTS idx_urls_domain ON urls(domain);

CREATE TABLE IF NOT EXISTS runs (
    run_id      TEXT PRIMARY KEY,
    layer       TEXT NOT NULL,
    topic       TEXT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    stats_json  TEXT
);
"""


class Db:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def cursor(self) -> Iterator[sqlite3.Cursor]:
        conn = self._connect()
        try:
            yield conn.cursor()
        finally:
            conn.close()

    # ---------- URL queue ----------

    def upsert_urls(self, records: Iterable[UrlRecord]) -> int:
        """Insert URLs; ignore on conflict (dedupe by canonical url)."""
        rows = [r.to_row() for r in records]
        if not rows:
            return 0
        with self.cursor() as cur:
            cur.executemany(
                """
                INSERT OR IGNORE INTO urls
                    (url, original_url, domain, source, topic, status, discovered_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            return cur.rowcount or 0

    def claim_pending(self, topic: str | None, status: str, limit: int) -> list[sqlite3.Row]:
        q = "SELECT * FROM urls WHERE status = ?"
        params: list = [status]
        if topic:
            q += " AND topic = ?"
            params.append(topic)
        q += " ORDER BY discovered_at ASC LIMIT ?"
        params.append(limit)
        with self.cursor() as cur:
            cur.execute(q, params)
            return cur.fetchall()

    def mark_status(
        self,
        url: str,
        status: str,
        *,
        layer: int | None = None,
        error: str | None = None,
        content_hash: str | None = None,
        fetched_at: str | None = None,
    ) -> None:
        with self.cursor() as cur:
            cur.execute(
                """
                UPDATE urls
                SET status = ?,
                    layer_used = COALESCE(?, layer_used),
                    last_error = ?,
                    content_hash = COALESCE(?, content_hash),
                    fetched_at = COALESCE(?, fetched_at),
                    attempts = attempts + 1
                WHERE url = ?
                """,
                (status, layer, error, content_hash, fetched_at, url),
            )

    def stats(self, topic: str | None = None) -> dict[str, int]:
        q = "SELECT status, COUNT(*) AS n FROM urls"
        params: list = []
        if topic:
            q += " WHERE topic = ?"
            params.append(topic)
        q += " GROUP BY status"
        with self.cursor() as cur:
            cur.execute(q, params)
            return {row["status"]: row["n"] for row in cur.fetchall()}

    # ---------- Runs ----------

    def start_run(self, run_id: str, layer: str, topic: str | None, started_at: str) -> None:
        with self.cursor() as cur:
            cur.execute(
                "INSERT INTO runs (run_id, layer, topic, started_at) VALUES (?, ?, ?, ?)",
                (run_id, layer, topic, started_at),
            )

    def finish_run(self, run_id: str, finished_at: str, stats: dict) -> None:
        with self.cursor() as cur:
            cur.execute(
                "UPDATE runs SET finished_at = ?, stats_json = ? WHERE run_id = ?",
                (finished_at, json.dumps(stats), run_id),
            )
