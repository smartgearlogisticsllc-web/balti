"""FastAPI application entrypoint for Balti."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router as api_router
from app.config import settings
from app.errors import BaltiError, ErrorCode
from app.services.cleanup import periodic_cleanup_loop, sweep_expired_temp_files
from app.services.processor import execute_download_job
from app.services.queue import job_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(sweep_expired_temp_files)

    job_manager.set_runner(execute_download_job)
    await job_manager.initialize()

    cleanup_stop = asyncio.Event()
    cleanup_task = asyncio.create_task(periodic_cleanup_loop(cleanup_stop))

    try:
        yield
    finally:
        cleanup_stop.set()
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await job_manager.shutdown()


app = FastAPI(
    title="Balti Media Downloader API",
    description="Authorized video and audio analysis, format inspection, and FFmpeg conversion service.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "Content-Length", "Accept-Ranges"],
)


@app.exception_handler(BaltiError)
async def handle_balti_error(_: Request, exc: BaltiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code.value,
                "title": exc.title,
                "message": exc.message,
                "hint": exc.hint,
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(loc) for loc in first.get("loc", []) if loc != "body")
    msg = first.get("msg", "Invalid request parameters.")
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": ErrorCode.INVALID_URL.value if field == "url" else "VALIDATION_ERROR",
                "title": "Invalid Input",
                "message": f"Invalid {field or 'request'}: {msg}",
                "hint": "Check your input and try again.",
            }
        },
    )


app.include_router(api_router)
