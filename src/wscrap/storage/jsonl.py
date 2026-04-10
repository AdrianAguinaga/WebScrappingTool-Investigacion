"""Append-only JSONL writer, rotated by run_id."""
from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any


class JsonlWriter:
    def __init__(self, directory: str | Path, run_id: str):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / f"{run_id}.jsonl"
        self._lock = Lock()

    def write(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            with self.file.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
