"""Automatic temporary directory management and TTL garbage collection."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
from pathlib import Path

from app.config import settings

logger = logging.getLogger("balti.cleanup")


def remove_job_directory(job_id: str) -> None:
    """Safely delete a job's isolated temporary folder."""
    if not job_id or "/" in job_id or "\\" in job_id or ".." in job_id:
        return
    target = (settings.temp_dir / job_id).resolve()
    if target.parent != settings.temp_dir.resolve():
        return
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)


def sweep_expired_temp_files(ttl_seconds: int | None = None) -> int:
    """Delete temporary job directories older than TTL. Returns count removed."""
    ttl = ttl_seconds if ttl_seconds is not None else settings.temp_file_ttl_seconds
    cutoff = time.time() - ttl
    removed = 0

    base = settings.temp_dir
    if not base.exists():
        return 0

    for entry in base.iterdir():
        try:
            if entry.is_dir():
                mtime = entry.stat().st_mtime
                # Check newest file inside directory as well
                newest = max(
                    [mtime, *(child.stat().st_mtime for child in entry.rglob("*") if child.exists())]
                )
                if newest < cutoff:
                    shutil.rmtree(entry, ignore_errors=True)
                    removed += 1
        except OSError:
            continue

    return removed


async def periodic_cleanup_loop(stop_event: asyncio.Event) -> None:
    """Background loop that purges expired temporary files periodically."""
    while not stop_event.is_set():
        try:
            count = await asyncio.to_thread(sweep_expired_temp_files)
            if count:
                logger.info("Purged %d expired temporary job directories", count)
        except Exception as exc:
            logger.warning("Cleanup sweep error: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.cleanup_interval_seconds)
        except TimeoutError:
            continue
