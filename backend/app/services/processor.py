"""Media fetching, FFmpeg video/audio merging, and audio format conversion."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import re
import subprocess
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadError, ExtractorError

from app.config import settings
from app.errors import BaltiError, ErrorCode, classify_extractor_error
from app.schemas import JobCreateRequest
from app.services.cleanup import remove_job_directory
from app.services.platforms.base import _SilentLogger
from app.services.queue import job_manager
from app.services.validator import detect_and_validate_url
from app.utils.filename import sanitize_filename
from app.utils.security import create_download_signature

logger = logging.getLogger("balti.processor")

MIME_TYPES: dict[str, str] = {
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "wav": "audio/wav",
}


class _UserCancelledError(Exception):
    """Raised internally when a user cancels an active download or FFmpeg job."""


def _format_speed(speed_bps: float | None) -> str | None:
    if not speed_bps or speed_bps <= 0:
        return None
    mbps = speed_bps / (1024 * 1024)
    if mbps >= 1.0:
        return f"{mbps:.1f} MB/s"
    kbps = speed_bps / 1024
    return f"{kbps:.0f} KB/s"


def _format_eta(eta_sec: float | int | None) -> str | None:
    if eta_sec is None or eta_sec < 0:
        return None
    secs = int(eta_sec)
    mins, rem = divmod(secs, 60)
    return f"{mins:02d}:{rem:02d}"


_FFMPEG_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_FFMPEG_STREAM_RE = re.compile(r"Stream\s+#\d+:\d+.*?:\s*(Video|Audio):\s*([A-Za-z0-9_]+)")


def _probe_via_ffmpeg_banner(file_path: Path) -> dict[str, Any]:
    """Fallback media inspector using `ffmpeg -i` when standalone ffprobe is unavailable."""
    try:
        completed = subprocess.run(
            [settings.resolved_ffmpeg, "-hide_banner", "-i", str(file_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
    except OSError:
        return {}

    text = f"{completed.stdout}\n{completed.stderr}"
    streams: list[dict[str, str]] = []
    for match in _FFMPEG_STREAM_RE.finditer(text):
        kind, codec = match.group(1).lower(), match.group(2).lower()
        streams.append({"codec_type": kind, "codec_name": codec})

    fmt_dict: dict[str, str] = {}
    dur_match = _FFMPEG_DURATION_RE.search(text)
    if dur_match:
        hrs = int(dur_match.group(1))
        mins = int(dur_match.group(2))
        secs = float(dur_match.group(3))
        fmt_dict["duration"] = str(hrs * 3600 + mins * 60 + secs)

    if not streams and not fmt_dict:
        return {}
    return {"streams": streams, "format": fmt_dict}


def _probe_media_sync(file_path: Path) -> dict[str, Any]:
    """Run ffprobe (or ffmpeg -i fallback) synchronously inside a worker thread."""
    cmd = [
        settings.resolved_ffprobe,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        if completed.returncode == 0 and completed.stdout:
            return json.loads(completed.stdout)
    except (OSError, json.JSONDecodeError):
        pass

    return _probe_via_ffmpeg_banner(file_path)


async def probe_media_info(file_path: Path) -> dict[str, Any]:
    """Inspect codecs and duration of a media file via ffprobe."""
    return await asyncio.to_thread(_probe_media_sync, file_path)


async def run_ffmpeg_with_progress(
    job_id: str,
    args: list[str],
    *,
    total_duration_sec: float | None,
    start_pct: float,
    end_pct: float,
    stage_name: str,
    status_label: str,
) -> None:
    """Execute FFmpeg in a worker thread via subprocess.Popen while streaming `-progress pipe:1`."""
    cmd = [
        settings.resolved_ffmpeg,
        "-y",
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-progress",
        "pipe:1",
        *args,
    ]

    await job_manager.update(
        job_id,
        stage=stage_name,
        progress_percent=start_pct,
        status_text=status_label,
        speed_text=None,
        eta_text=None,
    )

    loop = asyncio.get_running_loop()

    def _is_cancelled_sync() -> bool:
        state = job_manager._memory_jobs.get(job_id)
        return bool(state and (state.cancel_requested or state.stage == "cancelled"))

    def _run_sync() -> tuple[int, str]:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        job_manager.register_process(job_id, proc)
        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                if _is_cancelled_sync():
                    proc.kill()
                    raise _UserCancelledError()

                line = raw_line.strip()
                if (
                    line.startswith("out_time_us=")
                    and total_duration_sec
                    and total_duration_sec > 0
                ):
                    raw_val = line.split("=", 1)[1]
                    if raw_val.isdigit():
                        elapsed_sec = int(raw_val) / 1_000_000.0
                        ratio = min(1.0, max(0.0, elapsed_sec / total_duration_sec))
                        pct = start_pct + ratio * (end_pct - start_pct)
                        asyncio.run_coroutine_threadsafe(
                            job_manager.update(job_id, progress_percent=pct),
                            loop,
                        )

            stderr_text = proc.stderr.read() if proc.stderr else ""
            ret = proc.wait()
            if _is_cancelled_sync():
                raise _UserCancelledError()
            return ret, stderr_text
        finally:
            job_manager.unregister_process(job_id)

    returncode, stderr_output = await asyncio.to_thread(_run_sync)

    if await job_manager.is_cancelled(job_id):
        raise _UserCancelledError()

    if returncode != 0:
        logger.error("FFmpeg error for job %s: %s", job_id, stderr_output.strip())
        raise BaltiError(
            ErrorCode.CONVERSION_FAILED,
            "FFmpeg encountered an error while processing the selected media format.",
            hint="Try selecting an alternative resolution or original audio format.",
            status_code=500,
        )


async def merge_video_and_audio(
    job_id: str,
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    *,
    duration_sec: float | None = None,
) -> None:
    """Merge separate video and audio streams into a universally playable container."""
    audio_probe = await probe_media_info(audio_path)
    audio_streams = [
        s for s in audio_probe.get("streams", []) if s.get("codec_type") == "audio"
    ]
    audio_codec = (audio_streams[0].get("codec_name") or "").lower() if audio_streams else ""

    if duration_sec is None:
        fmt_dur = (audio_probe.get("format") or {}).get("duration")
        if fmt_dur:
            try:
                duration_sec = float(fmt_dur)
            except ValueError:
                pass

    target_ext = output_path.suffix.lstrip(".").lower()
    if target_ext == "mp4":
        # Copy video stream; copy AAC/MP3 audio or transcode Opus/Vorbis to AAC for iOS/QuickTime playback
        audio_args = (
            ["-c:a", "copy"]
            if audio_codec in ("aac", "mp3", "alac")
            else ["-c:a", "aac", "-b:a", "192k"]
        )
        ffmpeg_args = [
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            *audio_args,
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    else:
        ffmpeg_args = [
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c",
            "copy",
            str(output_path),
        ]

    await run_ffmpeg_with_progress(
        job_id,
        ffmpeg_args,
        total_duration_sec=duration_sec,
        start_pct=72.0,
        end_pct=98.0,
        stage_name="merging",
        status_label="Merging high-definition video and audio tracks...",
    )


async def convert_audio_file(
    job_id: str,
    input_path: Path,
    output_path: Path,
    *,
    output_format: str,
    bitrate_kbps: int | None,
    is_original_stream: bool,
    duration_sec: float | None = None,
) -> None:
    """Extract or transcode audio into MP3, M4A, AAC, or WAV via FFmpeg."""
    if duration_sec is None:
        probe = await probe_media_info(input_path)
        fmt_dur = (probe.get("format") or {}).get("duration")
        if fmt_dur:
            try:
                duration_sec = float(fmt_dur)
            except ValueError:
                pass

    kbps = bitrate_kbps or 192
    fmt = output_format.lower()

    if is_original_stream and fmt == "m4a":
        args = ["-i", str(input_path), "-vn", "-c:a", "copy", "-movflags", "+faststart", str(output_path)]
        label = "Extracting original source audio stream (lossless copy)..."
    elif fmt == "mp3":
        args = ["-i", str(input_path), "-vn", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", str(output_path)]
        label = f"Converting audio to MP3 ({kbps} kbps)..."
    elif fmt == "m4a":
        args = [
            "-i",
            str(input_path),
            "-vn",
            "-c:a",
            "aac",
            "-b:a",
            f"{kbps}k",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        label = f"Converting audio to M4A ({kbps} kbps)..."
    elif fmt == "aac":
        args = ["-i", str(input_path), "-vn", "-c:a", "aac", "-b:a", f"{kbps}k", "-f", "adts", str(output_path)]
        label = f"Converting audio to AAC ({kbps} kbps)..."
    elif fmt == "wav":
        args = ["-i", str(input_path), "-vn", "-c:a", "pcm_s16le", "-ar", "44100", str(output_path)]
        label = "Decoding audio to uncompressed 16-bit PCM WAV..."
    else:
        raise BaltiError(ErrorCode.CONVERSION_FAILED, f"Unsupported audio format: {fmt}")

    await run_ffmpeg_with_progress(
        job_id,
        args,
        total_duration_sec=duration_sec,
        start_pct=68.0,
        end_pct=98.0,
        stage_name="converting",
        status_label=label,
    )


def _resolve_downloaded_file(work_dir: Path, stem_prefix: str, fallback: str) -> Path:
    """Locate the actual downloaded media file on disk, ignoring .part/.ytdl artifacts."""
    cand = Path(fallback)
    if cand.exists() and cand.stat().st_size > 0:
        return cand
    matches = [
        p
        for p in work_dir.glob(f"{stem_prefix}.*")
        if p.is_file() and p.suffix.lower() not in (".part", ".ytdl")
    ]
    if matches:
        return max(matches, key=lambda p: p.stat().st_size)
    return cand


def _download_stream_sync(
    url: str,
    format_selector: str,
    outtmpl: str,
    on_progress: Any,
) -> dict[str, Any]:
    """Download a single stream synchronously inside worker thread via yt-dlp."""
    opts: dict[str, Any] = {
        "format": format_selector,
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": settings.extract_timeout_seconds,
        "allow_unplayable_formats": False,
        "logger": _SilentLogger(),
        "ffmpeg_location": settings.resolved_ffmpeg,
        "progress_hooks": [on_progress],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise BaltiError(ErrorCode.VIDEO_UNAVAILABLE, "Media stream could not be retrieved.")
        if "entries" in info and isinstance(info["entries"], list):
            info = next((e for e in info["entries"] if e), info)
        downloaded_path = ydl.prepare_filename(info)
        info["_downloaded_path"] = downloaded_path
        return info


async def execute_download_job(job_id: str, req: JobCreateRequest) -> None:
    """Full lifecycle runner for a queued Video or Audio download job."""
    work_dir = settings.temp_dir / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    loop = asyncio.get_running_loop()

    try:
        detected = detect_and_validate_url(req.url)
        await job_manager.update(
            job_id,
            stage="fetching",
            progress_percent=3.0,
            status_text=f"Connecting to {detected.platform_label} media stream...",
        )

        def make_progress_hook(min_pct: float, max_pct: float, label: str):
            last_emit = 0.0

            def _hook(d: dict[str, Any]) -> None:
                nonlocal last_emit
                state = job_manager._memory_jobs.get(job_id)
                if state and (state.cancel_requested or state.stage == "cancelled"):
                    raise _UserCancelledError()

                if d.get("status") == "downloading":
                    now = loop.time()
                    if now - last_emit < 0.25:
                        return
                    last_emit = now

                    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                    downloaded = d.get("downloaded_bytes") or 0
                    ratio = (downloaded / total) if total > 0 else 0.35
                    pct = min_pct + min(1.0, max(0.0, ratio)) * (max_pct - min_pct)
                    speed_str = _format_speed(d.get("speed"))
                    eta_str = _format_eta(d.get("eta"))

                    asyncio.run_coroutine_threadsafe(
                        job_manager.update(
                            job_id,
                            stage="fetching",
                            progress_percent=pct,
                            status_text=label,
                            speed_text=speed_str,
                            eta_text=eta_str,
                        ),
                        loop,
                    )

            return _hook

        target_ext = req.container.lower()
        final_path = work_dir / f"final_output.{target_ext}"

        if req.media_kind == "video":
            if req.needs_audio_merge:
                vid_hook = make_progress_hook(4.0, 52.0, "Downloading video stream...")
                vid_info = await asyncio.to_thread(
                    _download_stream_sync,
                    detected.normalized_url,
                    req.format_id,
                    str(work_dir / "raw_video.%(ext)s"),
                    vid_hook,
                )
                if await job_manager.is_cancelled(job_id):
                    raise _UserCancelledError()

                aud_hook = make_progress_hook(52.0, 70.0, "Downloading companion audio track...")
                aud_info = await asyncio.to_thread(
                    _download_stream_sync,
                    detected.normalized_url,
                    "bestaudio[ext=m4a]/bestaudio",
                    str(work_dir / "raw_audio.%(ext)s"),
                    aud_hook,
                )
                if await job_manager.is_cancelled(job_id):
                    raise _UserCancelledError()

                vid_file = _resolve_downloaded_file(
                    work_dir, "raw_video", vid_info["_downloaded_path"]
                )
                aud_file = _resolve_downloaded_file(
                    work_dir, "raw_audio", aud_info["_downloaded_path"]
                )
                duration_val = vid_info.get("duration")
                dur_sec = float(duration_val) if isinstance(duration_val, (int, float)) else None

                await merge_video_and_audio(
                    job_id,
                    vid_file,
                    aud_file,
                    final_path,
                    duration_sec=dur_sec,
                )
                vid_file.unlink(missing_ok=True)
                aud_file.unlink(missing_ok=True)
                source_title = req.title or vid_info.get("title")
            else:
                prog_hook = make_progress_hook(4.0, 88.0, "Downloading media stream...")
                vid_info = await asyncio.to_thread(
                    _download_stream_sync,
                    detected.normalized_url,
                    f"{req.format_id}/best[ext=mp4]/best",
                    str(work_dir / "raw_single.%(ext)s"),
                    prog_hook,
                )
                if await job_manager.is_cancelled(job_id):
                    raise _UserCancelledError()

                raw_file = _resolve_downloaded_file(
                    work_dir, "raw_single", vid_info["_downloaded_path"]
                )
                source_title = req.title or vid_info.get("title")
                if raw_file.suffix.lstrip(".").lower() == target_ext:
                    raw_file.replace(final_path)
                else:
                    dur_val = vid_info.get("duration")
                    dur_sec = float(dur_val) if isinstance(dur_val, (int, float)) else None
                    await run_ffmpeg_with_progress(
                        job_id,
                        ["-i", str(raw_file), "-c", "copy", "-movflags", "+faststart", str(final_path)],
                        total_duration_sec=dur_sec,
                        start_pct=88.0,
                        end_pct=98.0,
                        stage_name="merging",
                        status_label="Optimizing media container...",
                    )
                    raw_file.unlink(missing_ok=True)

            quality_suffix = req.resolution_label
        else:
            # Audio extraction & conversion workflow
            aud_hook = make_progress_hook(4.0, 66.0, "Downloading source audio stream...")
            aud_info = await asyncio.to_thread(
                _download_stream_sync,
                detected.normalized_url,
                f"{req.format_id}/bestaudio/best",
                str(work_dir / "raw_source_audio.%(ext)s"),
                aud_hook,
            )
            if await job_manager.is_cancelled(job_id):
                raise _UserCancelledError()

            raw_audio = _resolve_downloaded_file(
                work_dir, "raw_source_audio", aud_info["_downloaded_path"]
            )
            source_title = req.title or aud_info.get("title")
            dur_val = aud_info.get("duration")
            dur_sec = float(dur_val) if isinstance(dur_val, (int, float)) else None

            await convert_audio_file(
                job_id,
                raw_audio,
                final_path,
                output_format=target_ext,
                bitrate_kbps=req.audio_bitrate_kbps,
                is_original_stream=req.is_original_stream,
                duration_sec=dur_sec,
            )
            raw_audio.unlink(missing_ok=True)
            quality_suffix = (
                "Original"
                if req.is_original_stream
                else (f"{req.audio_bitrate_kbps}kbps" if req.audio_bitrate_kbps else "PCM")
            )

        if not final_path.exists() or final_path.stat().st_size == 0:
            raise BaltiError(
                ErrorCode.CONVERSION_FAILED,
                "Prepared output file was empty or missing.",
                status_code=500,
            )

        safe_name = sanitize_filename(source_title, target_ext, suffix=quality_suffix)
        signature, expires_at = create_download_signature(job_id)
        download_url = f"/api/v1/downloads/{job_id}?token={signature}&expires={expires_at}"

        await job_manager.update(
            job_id,
            stage="ready",
            progress_percent=100.0,
            status_text="Ready to save to your device.",
            speed_text=None,
            eta_text=None,
            output_path=str(final_path),
            filename=safe_name,
            filesize_bytes=final_path.stat().st_size,
            mime_type=MIME_TYPES.get(target_ext, "application/octet-stream"),
            download_url=download_url,
            expires_at=expires_at,
        )

    except _UserCancelledError:
        remove_job_directory(job_id)
        await job_manager.update(
            job_id,
            stage="cancelled",
            status_text="Download cancelled by user.",
            speed_text=None,
            eta_text=None,
        )
    except (DownloadError, ExtractorError) as exc:
        remove_job_directory(job_id)
        balti_err = classify_extractor_error(str(exc), "Source platform")
        await job_manager.update(
            job_id,
            stage="failed",
            status_text=balti_err.title,
            error={
                "code": balti_err.code.value,
                "title": balti_err.title,
                "message": balti_err.message,
                "hint": balti_err.hint,
            },
        )
    except BaltiError as exc:
        remove_job_directory(job_id)
        await job_manager.update(
            job_id,
            stage="failed",
            status_text=exc.title,
            error={
                "code": exc.code.value,
                "title": exc.title,
                "message": exc.message,
                "hint": exc.hint,
            },
        )
    except Exception as exc:
        logger.exception("Unexpected failure in job %s: %s", job_id, exc)
        remove_job_directory(job_id)
        await job_manager.update(
            job_id,
            stage="failed",
            status_text="Media Processing Failed",
            error={
                "code": ErrorCode.CONVERSION_FAILED.value,
                "title": "Media Processing Failed",
                "message": "An unexpected error occurred while preparing your media file.",
                "hint": "Please try analyzing the link again or selecting another format.",
            },
        )
