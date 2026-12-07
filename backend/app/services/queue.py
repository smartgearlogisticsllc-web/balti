"""Dual-mode Job Queue & State Store (Redis with automatic in-memory fallback)."""

from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Coroutine

from app.config import settings
from app.schemas import ErrorDetail, JobCreateRequest, JobStage, JobStatusResponse

logger = logging.getLogger("balti.queue")


@dataclass
class JobState:
    job_id: str
    request: dict[str, Any]
    stage: JobStage = "queued"
    progress_percent: float = 0.0
    status_text: str = "Queued for preparation..."
    speed_text: str | None = None
    eta_text: str | None = None
    output_path: str | None = None
    filename: str | None = None
    filesize_bytes: int | None = None
    mime_type: str | None = None
    download_url: str | None = None
    expires_at: int | None = None
    error: dict[str, Any] | None = None
    cancel_requested: bool = False
    created_at: float = 0.0

    def to_status_response(self) -> JobStatusResponse:
        err = ErrorDetail(**self.error) if self.error else None
        return JobStatusResponse(
            job_id=self.job_id,
            stage=self.stage,
            progress_percent=round(self.progress_percent, 1),
            status_text=self.status_text,
            speed_text=self.speed_text,
            eta_text=self.eta_text,
            filename=self.filename,
            filesize_bytes=self.filesize_bytes,
            mime_type=self.mime_type,
            download_url=self.download_url,
            expires_at=self.expires_at,
            error=err,
        )


JobRunnerFn = Callable[[str, JobCreateRequest], Coroutine[Any, Any, None]]


class JobManager:
    """Manages media preparation jobs across Redis (when configured) or local async workers."""

    REDIS_JOB_PREFIX = "balti:job:"
    REDIS_CANCEL_PREFIX = "balti:cancel:"
    REDIS_QUEUE_KEY = "balti:queue:jobs"

    def __init__(self) -> None:
        self._redis: Any = None
        self._using_redis: bool = False
        self._memory_jobs: dict[str, JobState] = {}
        self._active_processes: dict[str, Any] = {}
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_jobs)
        self._background_tasks: set[asyncio.Task[Any]] = set()
        self._runner: JobRunnerFn | None = None
        self._worker_task: asyncio.Task[Any] | None = None
        self._stop_event = asyncio.Event()

    @property
    def backend_mode(self) -> str:
        return "redis" if self._using_redis else "memory"

    def set_runner(self, runner: JobRunnerFn) -> None:
        self._runner = runner

    async def initialize(self) -> None:
        self._stop_event.clear()
        if settings.redis_url:
            try:
                import redis.asyncio as aioredis

                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                await asyncio.wait_for(client.ping(), timeout=3.0)
                self._redis = client
                self._using_redis = True
                logger.info("Connected to Redis queue backend at %s", settings.redis_url)
                if not settings.use_external_worker:
                    self._worker_task = asyncio.create_task(self._embedded_redis_worker_loop())
                return
            except Exception as exc:
                logger.warning(
                    "Redis unavailable (%s); falling back to in-memory async job queue", exc
                )
        self._using_redis = False

    async def shutdown(self) -> None:
        self._stop_event.set()
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        for proc in list(self._active_processes.values()):
            try:
                proc.kill()
            except OSError:
                pass
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def enqueue(self, req: JobCreateRequest) -> JobState:
        job_id = secrets.token_hex(12)
        state = JobState(
            job_id=job_id,
            request=req.model_dump(),
            created_at=time.time(),
        )
        await self._save_state(state)

        if self._using_redis and self._redis is not None:
            await self._redis.rpush(self.REDIS_QUEUE_KEY, job_id)
        else:
            task = asyncio.create_task(self._run_local_job(job_id, req))
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)

        return state

    async def _run_local_job(self, job_id: str, req: JobCreateRequest) -> None:
        if self._runner is None:
            return
        async with self._semaphore:
            if await self.is_cancelled(job_id):
                await self.update(
                    job_id,
                    stage="cancelled",
                    status_text="Download cancelled by user.",
                )
                return
            await self._runner(job_id, req)

    async def _embedded_redis_worker_loop(self) -> None:
        """Consume queued Redis jobs when running in single-process Redis mode."""
        while not self._stop_event.is_set() and self._redis is not None:
            try:
                item = await self._redis.blpop(self.REDIS_QUEUE_KEY, timeout=2)
                if not item:
                    continue
                _, job_id = item
                state = await self.get(job_id)
                if state and self._runner:
                    req = JobCreateRequest(**state.request)
                    task = asyncio.create_task(self._run_local_job(job_id, req))
                    self._background_tasks.add(task)
                    task.add_done_callback(self._background_tasks.discard)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Redis worker loop error: %s", exc)
                await asyncio.sleep(1.0)

    async def consume_once_from_redis(self, timeout: int = 5) -> bool:
        """Used by standalone worker.py process."""
        if not self._using_redis or self._redis is None or self._runner is None:
            return False
        item = await self._redis.blpop(self.REDIS_QUEUE_KEY, timeout=timeout)
        if not item:
            return False
        _, job_id = item
        state = await self.get(job_id)
        if not state:
            return False
        req = JobCreateRequest(**state.request)
        await self._run_local_job(job_id, req)
        return True

    async def get(self, job_id: str) -> JobState | None:
        if self._using_redis and self._redis is not None:
            raw = await self._redis.get(f"{self.REDIS_JOB_PREFIX}{job_id}")
            if not raw:
                return None
            return JobState(**json.loads(raw))
        return self._memory_jobs.get(job_id)

    async def update(self, job_id: str, **fields: Any) -> JobState | None:
        state = await self.get(job_id)
        if state is None:
            return None
        for key, value in fields.items():
            if hasattr(state, key):
                setattr(state, key, value)
        await self._save_state(state)
        return state

    async def cancel(self, job_id: str) -> JobState | None:
        state = await self.get(job_id)
        if state is None:
            return None

        if self._using_redis and self._redis is not None:
            await self._redis.setex(
                f"{self.REDIS_CANCEL_PREFIX}{job_id}",
                settings.download_token_ttl_seconds,
                "1",
            )

        proc = self._active_processes.pop(job_id, None)
        if proc is not None:
            is_running = (
                proc.poll() is None if hasattr(proc, "poll") else proc.returncode is None
            )
            if is_running:
                try:
                    proc.kill()
                except OSError:
                    pass

        if state.stage not in ("ready", "failed"):
            state.cancel_requested = True
            state.stage = "cancelled"
            state.status_text = "Download cancelled."
            await self._save_state(state)
        return state

    async def is_cancelled(self, job_id: str) -> bool:
        if self._using_redis and self._redis is not None:
            flag = await self._redis.get(f"{self.REDIS_CANCEL_PREFIX}{job_id}")
            if flag == "1":
                return True
        state = self._memory_jobs.get(job_id)
        return bool(state and (state.cancel_requested or state.stage == "cancelled"))

    def register_process(self, job_id: str, proc: Any) -> None:
        self._active_processes[job_id] = proc

    def unregister_process(self, job_id: str) -> None:
        self._active_processes.pop(job_id, None)

    async def _save_state(self, state: JobState) -> None:
        self._memory_jobs[state.job_id] = state
        if self._using_redis and self._redis is not None:
            ttl = max(settings.download_token_ttl_seconds, settings.temp_file_ttl_seconds) + 300
            await self._redis.setex(
                f"{self.REDIS_JOB_PREFIX}{state.job_id}",
                ttl,
                json.dumps(asdict(state)),
            )


job_manager = JobManager()
