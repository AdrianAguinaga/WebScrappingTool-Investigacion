"""Layer 3 — Playwright fallback.

Runs only on URLs marked status='needs_fallback'. Uses Chromium headless,
renders the page, then hands the final HTML back to Trafilatura.

Concurrency is bounded by `fallback_concurrency` in settings.yaml.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from wscrap.config import get_settings
from wscrap.extract.trafilatura_extract import extract_from_html
from wscrap.storage.db import Db
from wscrap.storage.jsonl import JsonlWriter
from wscrap.utils.logging import get_logger

log = get_logger("fallback.playwright")


async def _process_one(context, row, writer: JsonlWriter, db: Db) -> str:
    url = row["url"]
    s = get_settings()
    page = await context.new_page()
    try:
        try:
            await page.goto(
                url,
                wait_until=s.fallback_wait_until,
                timeout=s.fallback_timeout * 1000,
            )
        except Exception as e:
            db.mark_status(url, "failed", layer=3, error=f"goto:{type(e).__name__}")
            log.warning("layer3_goto_failed", url=url, err=str(e))
            return "failed"

        try:
            html = await page.content()
        except Exception as e:
            db.mark_status(url, "failed", layer=3, error=f"content:{type(e).__name__}")
            return "failed"

        result = extract_from_html(html, url)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not result.ok or not result.data:
            db.mark_status(url, "failed", layer=3, error=f"layer3:{result.reason}")
            log.info("layer3_empty", url=url, reason=result.reason)
            return "failed"

        doc = {
            **result.data,
            "source": row["source"],
            "topic": row["topic"],
            "layer": 3,
            "fetched_at": now,
        }
        writer.write(doc)
        db.mark_status(url, "ok", layer=3, content_hash=doc["hash"], fetched_at=now)
        log.info("layer3_ok", url=url, words=doc["word_count"])
        return "ok"
    finally:
        await page.close()


async def _runner(topic: str | None, limit: int) -> dict[str, int]:
    from playwright.async_api import async_playwright

    s = get_settings()
    db = Db(s.sqlite_file)
    run_id = datetime.now(timezone.utc).strftime("fallback-%Y%m%d-%H%M%S")
    writer = JsonlWriter(s.jsonl_path, run_id)

    rows = db.claim_pending(topic, status="needs_fallback", limit=limit)
    if not rows:
        log.info("layer3_empty_queue")
        return {"claimed": 0, "ok": 0, "failed": 0}

    sem = asyncio.Semaphore(s.fallback_concurrency)
    stats = {"claimed": len(rows), "ok": 0, "failed": 0}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=s.user_agent)

        async def bounded(row):
            async with sem:
                outcome = await _process_one(context, row, writer, db)
                stats[outcome] = stats.get(outcome, 0) + 1

        await asyncio.gather(*(bounded(r) for r in rows))
        await context.close()
        await browser.close()

    log.info("layer3_done", **stats)
    return stats


def run_fallback(topic: str | None = None, limit: int = 500) -> dict[str, int]:
    return asyncio.run(_runner(topic, limit))
