"""wscrap CLI — orchestrates the 3 layers.

Commands:
    wscrap discover  --topic T [--sources a,b,c]
    wscrap extract   --topic T [--limit N]
    wscrap fallback  --topic T [--limit N]
    wscrap run-all   --topic T
    wscrap stats     [--topic T]
    wscrap export    --topic T --out FILE
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from wscrap.config import get_settings
from wscrap.storage.db import Db
from wscrap.utils.logging import setup_logging, get_logger

app = typer.Typer(add_completion=False, help="3-layer scraping pipeline.")
console = Console()
log = get_logger("cli")


# ---------- helpers ----------

ALL_SOURCES = ["seeds", "feeds", "sitemaps", "search", "social"]
SOCIAL_PLATFORMS = ["reddit", "mastodon", "bluesky", "x"]


def _build_sources(topic: str, which: list[str]):
    from wscrap.discovery import (
        SeedSource, FeedSource, SitemapSource, SearchSource,
    )
    from wscrap.discovery.social import (
        RedditSource, MastodonSource, BlueskySource, XSource,
    )

    mapping = {
        "seeds": [SeedSource],
        "feeds": [FeedSource],
        "sitemaps": [SitemapSource],
        "search": [SearchSource],
        "social": [RedditSource, MastodonSource, BlueskySource, XSource],
    }
    out = []
    for key in which:
        for cls in mapping.get(key, []):
            out.append(cls(topic))
    return out


def _run_id(prefix: str) -> str:
    return datetime.now(timezone.utc).strftime(f"{prefix}-%Y%m%d-%H%M%S")


# ---------- commands ----------

@app.command()
def discover(
    topic: str = typer.Option(..., "--topic", "-t"),
    sources: str = typer.Option(
        ",".join(ALL_SOURCES),
        "--sources",
        help=f"Comma-separated: {','.join(ALL_SOURCES)}",
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    """Layer 1 — discover URLs and enqueue them in SQLite."""
    setup_logging("DEBUG" if verbose else "INFO")
    s = get_settings()
    db = Db(s.sqlite_file)
    which = [x.strip() for x in sources.split(",") if x.strip()]
    unknown = [x for x in which if x not in ALL_SOURCES]
    if unknown:
        typer.echo(f"Unknown source(s): {unknown}. Valid: {ALL_SOURCES}", err=True)
        raise typer.Exit(2)

    run_id = _run_id("discover")
    db.start_run(run_id, layer="discovery", topic=topic, started_at=datetime.now(timezone.utc).isoformat())

    per_source: dict[str, int] = {}
    total_inserted = 0
    for src in _build_sources(topic, which):
        try:
            records = list(src.discover())
        except Exception as e:
            log.warning("discovery_source_failed", source=src.name, err=str(e))
            continue
        inserted = db.upsert_urls(records)
        per_source[src.name] = per_source.get(src.name, 0) + inserted
        total_inserted += inserted
        log.info("discovery_source_done", source=src.name, found=len(records), inserted=inserted)

    db.finish_run(
        run_id,
        finished_at=datetime.now(timezone.utc).isoformat(),
        stats={"per_source": per_source, "inserted": total_inserted},
    )
    console.print(f"[bold green]Discovery done:[/] {total_inserted} new URLs for topic '{topic}'")
    for k, v in per_source.items():
        console.print(f"  - {k}: {v}")


@app.command()
def extract(
    topic: Optional[str] = typer.Option(None, "--topic", "-t"),
    limit: int = typer.Option(500, "--limit", "-n"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    """Layer 2 — drain pending URLs with Scrapy + Trafilatura."""
    setup_logging("DEBUG" if verbose else "INFO")
    # Import lazily because Scrapy installs a twisted reactor at import time.
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    from scrapy.utils.log import configure_logging
    import os

    os.environ.setdefault(
        "SCRAPY_SETTINGS_MODULE",
        "wscrap.extract.scrapy_project.settings",
    )
    settings = get_project_settings()
    run_id = _run_id("extract")
    settings.set("WSCRAP_RUN_ID", run_id)

    configure_logging(settings)
    process = CrawlerProcess(settings)
    process.crawl(
        "queue",
        topic=topic,
        limit=limit,
    )
    process.start()
    console.print(f"[bold green]Extraction run {run_id} finished.[/]")
    _print_stats(topic)


@app.command()
def fallback(
    topic: Optional[str] = typer.Option(None, "--topic", "-t"),
    limit: int = typer.Option(500, "--limit", "-n"),
    concurrency: Optional[int] = typer.Option(None, "--concurrency", "-c"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    """Layer 3 — Playwright fallback for URLs flagged needs_fallback."""
    setup_logging("DEBUG" if verbose else "INFO")
    if concurrency is not None:
        # runtime override — simplest path is to mutate settings cache
        s = get_settings()
        s.fallback_concurrency = concurrency
    from wscrap.fallback.playwright_runner import run_fallback as _rf
    stats = _rf(topic=topic, limit=limit)
    console.print(f"[bold green]Fallback done:[/] {stats}")
    _print_stats(topic)


@app.command("run-all")
def run_all(
    topic: str = typer.Option(..., "--topic", "-t"),
    sources: str = typer.Option(",".join(ALL_SOURCES), "--sources"),
    limit: int = typer.Option(1000, "--limit", "-n"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    """Run Discovery -> Extract -> Fallback for a topic, in sequence."""
    discover(topic=topic, sources=sources, verbose=verbose)
    extract(topic=topic, limit=limit, verbose=verbose)
    fallback(topic=topic, limit=limit, concurrency=None, verbose=verbose)


@app.command()
def stats(topic: Optional[str] = typer.Option(None, "--topic", "-t")):
    """Show counts by URL status."""
    _print_stats(topic)


def _print_stats(topic: str | None) -> None:
    s = get_settings()
    db = Db(s.sqlite_file)
    counts = db.stats(topic)
    table = Table(title=f"URL status{f' — {topic}' if topic else ''}")
    table.add_column("status")
    table.add_column("count", justify="right")
    for k in ("pending", "ok", "needs_fallback", "failed", "skipped"):
        table.add_row(k, str(counts.get(k, 0)))
    console.print(table)


@app.command()
def export(
    topic: str = typer.Option(..., "--topic", "-t"),
    out: Path = typer.Option(..., "--out", "-o"),
    min_words: int = typer.Option(0, "--min-words"),
):
    """Merge all per-run JSONL files into a single export for a topic.

    Keeps only documents whose URL is marked `ok` in SQLite *and* belongs to
    the requested topic.
    """
    s = get_settings()
    db = Db(s.sqlite_file)
    with db.cursor() as cur:
        cur.execute(
            "SELECT url, content_hash FROM urls WHERE status='ok' AND topic=?",
            (topic,),
        )
        ok_urls = {row["url"] for row in cur.fetchall()}

    if not ok_urls:
        console.print("[yellow]No ok URLs for this topic.[/]")
        raise typer.Exit(1)

    out.parent.mkdir(parents=True, exist_ok=True)
    seen_hashes: set[str] = set()
    total = 0
    with out.open("w", encoding="utf-8") as sink:
        for jf in sorted(s.jsonl_path.glob("*.jsonl")):
            with jf.open("r", encoding="utf-8") as f:
                for line in f:
                    try:
                        doc = json.loads(line)
                    except Exception:
                        continue
                    if doc.get("topic") != topic:
                        continue
                    if doc.get("url") not in ok_urls:
                        continue
                    h = doc.get("hash")
                    if h and h in seen_hashes:
                        continue
                    if doc.get("word_count", 0) < min_words:
                        continue
                    if h:
                        seen_hashes.add(h)
                    sink.write(json.dumps(doc, ensure_ascii=False) + "\n")
                    total += 1
    console.print(f"[bold green]Exported[/] {total} docs -> {out}")


if __name__ == "__main__":
    app()
