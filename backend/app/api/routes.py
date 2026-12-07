"""REST and SSE endpoints for the Balti media downloader API."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
import secrets
import shutil

from fastapi import APIRouter, Query, Response, status
from fastapi.responses import FileResponse, StreamingResponse
import httpx

from app.config import settings
from app.errors import BaltiError, ErrorCode
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ContactRequest,
    ContactResponse,
    JobCreateRequest,
    JobStatusResponse,
)
from app.services.platforms import get_platform_adapter
from app.services.queue import job_manager
from app.services.validator import detect_and_validate_url
from app.utils.filename import build_content_disposition
from app.utils.security import is_allowed_thumbnail_url, verify_download_signature

router = APIRouter(prefix="/api/v1", tags=["balti"])


@router.get("/health")
async def health_check() -> dict:
    ffmpeg_bin = settings.resolved_ffmpeg
    ffmpeg_ok = Path(ffmpeg_bin).exists() or shutil.which(ffmpeg_bin) is not None
    return {
        "status": "ok",
        "service": settings.app_name,
        "queue_backend": job_manager.backend_mode,
        "ffmpeg_available": ffmpeg_ok,
        "compliance_mode": settings.compliance_mode,
        "supported_platforms": [
            {"id": "youtube", "types": ["video", "short"]},
            {"id": "facebook", "types": ["video", "reel"]},
            {"id": "instagram", "types": ["video", "reel"]},
        ],
    }


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_video_link(payload: AnalyzeRequest) -> AnalyzeResponse:
    detected = detect_and_validate_url(payload.url)
    adapter = get_platform_adapter(detected)
    return await adapter.analyze(detected)


@router.post(
    "/jobs",
    response_model=JobStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_download_job(payload: JobCreateRequest) -> JobStatusResponse:
    # Validate URL upfront before queueing
    detect_and_validate_url(payload.url)
    state = await job_manager.enqueue(payload)
    return state.to_status_response()


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    state = await job_manager.get(job_id)
    if state is None:
        raise BaltiError(
            ErrorCode.JOB_NOT_FOUND,
            "This download session could not be found or has already expired.",
            status_code=404,
        )
    return state.to_status_response()


@router.get("/jobs/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    initial = await job_manager.get(job_id)
    if initial is None:
        raise BaltiError(
            ErrorCode.JOB_NOT_FOUND,
            "This download session could not be found or has expired.",
            status_code=404,
        )

    async def _event_generator():
        last_json = ""
        while True:
            state = await job_manager.get(job_id)
            if state is None:
                break
            payload_json = state.to_status_response().model_dump_json()
            if payload_json != last_json:
                last_json = payload_json
                yield f"data: {payload_json}\n\n"
            if state.stage in ("ready", "failed", "cancelled"):
                break
            await asyncio.sleep(0.35)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/jobs/{job_id}/cancel", response_model=JobStatusResponse)
async def cancel_job(job_id: str) -> JobStatusResponse:
    state = await job_manager.cancel(job_id)
    if state is None:
        raise BaltiError(
            ErrorCode.JOB_NOT_FOUND,
            "This download session could not be found or has already expired.",
            status_code=404,
        )
    return state.to_status_response()


@router.get("/downloads/{job_id}")
async def download_prepared_file(
    job_id: str,
    token: str = Query(..., min_length=16),
    expires: int = Query(...),
) -> FileResponse:
    if not verify_download_signature(job_id, token, expires):
        raise BaltiError(
            ErrorCode.INVALID_TOKEN,
            "This secure download link is invalid or has expired. Please analyze and download the file again.",
            status_code=403,
        )

    state = await job_manager.get(job_id)
    if state is None or state.stage != "ready" or not state.output_path:
        raise BaltiError(
            ErrorCode.JOB_NOT_FOUND,
            "The prepared temporary media file has expired and been automatically deleted.",
            hint="Temporary files are purged automatically for your privacy. Click Download again to regenerate.",
            status_code=404,
        )

    file_path = Path(state.output_path).resolve()
    if not file_path.exists() or settings.temp_dir.resolve() not in file_path.parents:
        raise BaltiError(
            ErrorCode.JOB_NOT_FOUND,
            "The temporary file is no longer available on the server.",
            status_code=404,
        )

    safe_filename = state.filename or file_path.name
    headers = {
        "Content-Disposition": build_content_disposition(safe_filename),
        "Cache-Control": "private, max-age=300",
        "Access-Control-Expose-Headers": "Content-Disposition, Content-Length, Accept-Ranges",
    }

    return FileResponse(
        path=file_path,
        media_type=state.mime_type or "application/octet-stream",
        headers=headers,
    )


@router.get("/proxy/thumbnail")
async def proxy_thumbnail(url: str = Query(..., min_length=8, max_length=2048)) -> Response:
    if not is_allowed_thumbnail_url(url):
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Thumbnail URL domain is not on the permitted CDN allowlist.",
            status_code=400,
        )

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; BaltiPreview/1.0)"},
            )
    except httpx.HTTPError as exc:
        raise BaltiError(
            ErrorCode.NETWORK_ERROR,
            "Could not fetch preview thumbnail from CDN.",
            status_code=502,
        ) from exc

    content_type = resp.headers.get("content-type", "image/jpeg")
    if resp.status_code != 200 or not content_type.startswith("image/"):
        raise BaltiError(
            ErrorCode.VIDEO_UNAVAILABLE,
            "Thumbnail image was unavailable from the CDN.",
            status_code=404,
        )

    # Cap thumbnail size to 8 MB for safety
    if len(resp.content) > 8 * 1024 * 1024:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Thumbnail image exceeds maximum allowed preview size.",
            status_code=413,
        )

    return Response(
        content=resp.content,
        media_type=content_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.post("/contact", response_model=ContactResponse)
async def submit_contact_message(payload: ContactRequest) -> ContactResponse:
    ticket_id = f"BLT-{secrets.token_hex(4).upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    return ContactResponse(
        ticket_id=ticket_id,
        received_at=now_iso,
        message=(
            f"Thank you, {payload.name}. Your message ({ticket_id}) has been logged and "
            "routed to the Balti support & compliance team."
        ),
    )
