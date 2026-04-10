"""Configuration loader: settings.yaml + .env overrides."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"


class Settings(BaseModel):
    # HTTP
    user_agent: str
    request_timeout: int = 20
    robotstxt_obey: bool = True
    concurrent_requests: int = 16
    concurrent_per_domain: int = 2
    download_delay: float = 0.5

    # Trafilatura thresholds
    min_text_chars: int = 300
    min_word_count: int = 60

    # Playwright
    fallback_concurrency: int = 4
    fallback_timeout: int = 30
    fallback_wait_until: str = "networkidle"

    # Storage
    sqlite_path: str = "data/state/state.db"
    jsonl_dir: str = "data/raw"
    log_dir: str = "data/logs"

    # Discovery
    max_urls_per_source: int = 2000

    # --- resolved paths & env-derived ---
    project_root: Path = Field(default=PROJECT_ROOT, exclude=True)

    def path(self, rel: str) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else self.project_root / p

    @property
    def sqlite_file(self) -> Path:
        return self.path(self.sqlite_path)

    @property
    def jsonl_path(self) -> Path:
        return self.path(self.jsonl_dir)

    @property
    def log_path(self) -> Path:
        return self.path(self.log_dir)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    raw = _load_yaml(CONFIG_DIR / "settings.yaml")
    # Env overrides take precedence (WSCRAP_USER_AGENT, etc.)
    if ua := os.getenv("WSCRAP_USER_AGENT"):
        raw["user_agent"] = ua
    s = Settings(**raw)
    # ensure runtime dirs exist
    s.sqlite_file.parent.mkdir(parents=True, exist_ok=True)
    s.jsonl_path.mkdir(parents=True, exist_ok=True)
    s.log_path.mkdir(parents=True, exist_ok=True)
    return s


def load_topic_config(file_name: str, topic: str) -> Any:
    """Load a per-topic list from a YAML file under config/.

    Example: load_topic_config('feeds.yaml', 'ai_accounting') -> list[str]
    """
    data = _load_yaml(CONFIG_DIR / file_name)
    return data.get(topic, [])


def load_seeds(topic: str) -> list[str]:
    data = _load_yaml(CONFIG_DIR / "seeds" / f"{topic}.yaml")
    return data.get(topic, []) if isinstance(data, dict) else []


def load_social_config(topic: str) -> dict[str, Any]:
    data = _load_yaml(CONFIG_DIR / "seeds" / "social.yaml")
    return data.get(topic, {}) if isinstance(data, dict) else {}
