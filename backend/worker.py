"""Standalone Redis background job worker for multi-container deployments."""

from __future__ import annotations

import asyncio
import logging
import signal

from app.config import settings
from app.services.processor import execute_download_job
from app.services.queue import job_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("balti.worker")


async def run_worker() -> None:
    settings.use_external_worker = True
    job_manager.set_runner(execute_download_job)
    await job_manager.initialize()

    if job_manager.backend_mode != "redis":
        logger.error("REDIS_URL is not reachable. Standalone worker requires Redis.")
        return

    stop_event = asyncio.Event()

    def _request_stop(*_) -> None:
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _request_stop)
        except (ValueError, OSError):
            pass

    logger.info("Balti Redis worker started (max_concurrent_jobs=%d)", settings.max_concurrent_jobs)
    try:
        while not stop_event.is_set():
            await job_manager.consume_once_from_redis(timeout=3)
    finally:
        await job_manager.shutdown()


if __name__ == "__main__":
    asyncio.run(run_worker())
