"""Comprehensive functional and integration tests for the Balti backend."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import subprocess
import time
from unittest.mock import patch

import httpx
import pytest

from app.config import settings
from app.errors import BaltiError, ErrorCode, classify_extractor_error
from app.main import app
from app.services.cleanup import sweep_expired_temp_files
from app.services.formats import extract_media_options
from app.services.processor import convert_audio_file, merge_video_and_audio, probe_media_info
from app.services.queue import JobState, job_manager
from app.services.validator import detect_and_validate_url
from app.utils.filename import build_content_disposition, sanitize_filename
from app.utils.security import (
    create_download_signature,
    is_allowed_thumbnail_url,
    verify_download_signature,
)


# ---------------------------------------------------------------------------
# 1. URL Detection & Validation
# ---------------------------------------------------------------------------
class TestUrlValidation:
    @pytest.mark.parametrize(
        ("url", "expected_platform", "expected_type"),
        [
            ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube", "video"),
            ("https://youtu.be/dQw4w9WgXcQ?si=test123", "youtube", "video"),
            ("https://www.youtube.com/shorts/aqz-KE-bpKQ", "youtube", "short"),
            ("youtube.com/watch?v=aqz-KE-bpKQ", "youtube", "video"),
            ("https://www.facebook.com/watch/?v=10153231379946729", "facebook", "video"),
            ("https://www.facebook.com/reel/123456789012345", "facebook", "reel"),
            ("https://fb.watch/abcXYZ123/", "facebook", "video"),
            ("https://www.instagram.com/reel/C8abcDEF123/", "instagram", "reel"),
            ("https://www.instagram.com/p/C8abcDEF123/", "instagram", "video"),
        ],
    )
    def test_valid_supported_links(self, url: str, expected_platform: str, expected_type: str):
        res = detect_and_validate_url(url)
        assert res.platform == expected_platform
        assert res.content_type == expected_type

    @pytest.mark.parametrize(
        "bad_url",
        [
            "",
            "   ",
            "not-a-valid-link",
            "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
            "http://127.0.0.1:8000/secret",
            "http://192.168.1.1/video.mp4",
            "https://www.youtube.com/",
            "https://www.youtube.com/@BlenderFoundation",
            "https://www.facebook.com/",
            "https://www.instagram.com/explore/",
        ],
    )
    def test_invalid_urls_rejected(self, bad_url: str):
        with pytest.raises(BaltiError) as exc_info:
            detect_and_validate_url(bad_url)
        assert exc_info.value.code == ErrorCode.INVALID_URL

    @pytest.mark.parametrize(
        "unsupported_url",
        [
            "https://vimeo.com/76979871",
            "https://www.tiktok.com/@creator/video/7123456789",
            "https://example.com/movie.mp4",
        ],
    )
    def test_unsupported_platforms_rejected(self, unsupported_url: str):
        with pytest.raises(BaltiError) as exc_info:
            detect_and_validate_url(unsupported_url)
        assert exc_info.value.code == ErrorCode.UNSUPPORTED_PLATFORM


# ---------------------------------------------------------------------------
# 2. Error Classification & Filename/Security Helpers
# ---------------------------------------------------------------------------
def test_error_classification():
    assert classify_extractor_error("This video is DRM protected", "YouTube").code == ErrorCode.DRM_PROTECTED
    assert classify_extractor_error("Private video. Sign in if you've been granted access", "YouTube").code == ErrorCode.PRIVATE_OR_RESTRICTED
    assert classify_extractor_error("Video unavailable. This video has been removed", "YouTube").code == ErrorCode.VIDEO_UNAVAILABLE
    assert classify_extractor_error("getaddrinfo failed", "Instagram").code == ErrorCode.NETWORK_ERROR
    assert classify_extractor_error("HTTP Error 429: Too Many Requests", "Facebook").code == ErrorCode.RATE_LIMITED


def test_filename_sanitization_and_headers():
    safe = sanitize_filename('My Awesome: Video / "2026" | 4K*?', "mp4", suffix="1080p Full HD")
    assert safe == "My Awesome Video 2026 4K (1080p Full HD).mp4"

    reserved = sanitize_filename("CON", "mp3")
    assert reserved == "CON_media.mp3"

    unicode_name = sanitize_filename("Café Música 東京", "m4a")
    header = build_content_disposition(unicode_name)
    assert "filename=" in header
    assert "filename*=UTF-8''" in header


def test_hmac_signatures_and_ssrf_guard():
    sig, exp = create_download_signature("job123", expires_at=int(time.time()) + 300)
    assert verify_download_signature("job123", sig, exp) is True
    assert verify_download_signature("job999", sig, exp) is False
    assert verify_download_signature("job123", "0" * 64, exp) is False
    assert verify_download_signature("job123", sig, int(time.time()) - 10) is False

    assert is_allowed_thumbnail_url("https://i.ytimg.com/vi/aqz-KE-bpKQ/maxresdefault.jpg") is True
    assert is_allowed_thumbnail_url("https://scontent.cdninstagram.com/v/thumb.jpg") is True
    assert is_allowed_thumbnail_url("http://127.0.0.1/internal.jpg") is False
    assert is_allowed_thumbnail_url("https://evil.example.com/ytimg.com.jpg") is False


# ---------------------------------------------------------------------------
# 3. Dynamic Format Detection & Audio Fidelity Rules
# ---------------------------------------------------------------------------
def test_dynamic_format_extraction_landscape_and_audio_fidelity():
    sample_info = {
        "id": "aqz-KE-bpKQ",
        "title": "Big Buck Bunny 60fps 4K",
        "duration": 60,
        "formats": [
            {
                "format_id": "140",
                "url": "https://cdn.example/audio.m4a",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "abr": 128.8,
                "asr": 44100,
                "filesize": 966_000,
            },
            {
                "format_id": "18",
                "url": "https://cdn.example/360p.mp4",
                "ext": "mp4",
                "width": 640,
                "height": 360,
                "fps": 30,
                "vcodec": "avc1.42001E",
                "acodec": "mp4a.40.2",
                "filesize": 4_500_000,
            },
            {
                "format_id": "299",
                "url": "https://cdn.example/1080p60.mp4",
                "ext": "mp4",
                "width": 1920,
                "height": 1080,
                "fps": 60,
                "vcodec": "avc1.64002a",
                "acodec": "none",
                "filesize": 24_000_000,
            },
            {
                "format_id": "315",
                "url": "https://cdn.example/2160p60.webm",
                "ext": "webm",
                "width": 3840,
                "height": 2160,
                "fps": 60,
                "vcodec": "vp9",
                "acodec": "none",
                "filesize": 80_000_000,
            },
        ],
    }

    videos, src_audio, audios = extract_media_options(sample_info)

    # Only genuinely available tiers (2160p, 1080p, 360p) are returned
    tiers = [v.resolution_tier for v in videos]
    assert tiers == [2160, 1080, 360]
    assert videos[0].is_best_quality is True
    assert videos[0].resolution_label == "2160p 4K"
    assert videos[1].is_best_quality is False
    assert videos[1].needs_audio_merge is True
    assert videos[1].includes_audio is True
    # Merged size includes audio bytes
    assert videos[1].filesize_bytes == 24_966_000

    # Audio source fidelity checks
    assert src_audio.has_audio is True
    assert src_audio.bitrate_kbps == 129
    assert audios[0].is_original_stream is True

    mp3_320 = next(a for a in audios if a.output_format == "mp3" and a.bitrate_kbps == 320)
    mp3_128 = next(a for a in audios if a.output_format == "mp3" and a.bitrate_kbps == 128)
    assert mp3_320.exceeds_source_bitrate is True
    assert "without improving original audio quality" in mp3_320.quality_notice
    assert mp3_128.exceeds_source_bitrate is False


def test_vertical_shorts_and_drm_rejection():
    vertical_info = {
        "duration": 15,
        "formats": [
            {
                "format_id": "reel-hd",
                "url": "https://cdn.example/reel.mp4",
                "ext": "mp4",
                "width": 1080,
                "height": 1920,
                "fps": 30,
                "vcodec": "avc1",
                "acodec": "mp4a",
            }
        ],
    }
    videos, _, _ = extract_media_options(vertical_info)
    assert len(videos) == 1
    assert videos[0].resolution_tier == 1080
    assert videos[0].resolution_label == "1080p Full HD"
    assert videos[0].dimensions == "1080×1920"

    drm_only_info = {
        "formats": [
            {
                "format_id": "drm-1",
                "url": "https://cdn.example/enc.mpd",
                "ext": "mp4",
                "vcodec": "avc1",
                "acodec": "mp4a",
                "has_drm": True,
            }
        ]
    }
    with pytest.raises(BaltiError) as exc_info:
        extract_media_options(drm_only_info)
    assert exc_info.value.code == ErrorCode.DRM_PROTECTED


# ---------------------------------------------------------------------------
# 4. Real FFmpeg Media Merging & Audio Conversion Tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_real_ffmpeg_merge_and_audio_conversions(tmp_path: Path):
    ffmpeg = settings.resolved_ffmpeg
    raw_video = tmp_path / "video_only.mp4"
    raw_audio = tmp_path / "audio_only.m4a"

    # Generate 1.5s synthetic 360p H.264 video (no audio) and 440Hz AAC audio
    r1 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1.5:size=640x360:rate=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(raw_video),
        ],
        capture_output=True,
        check=False,
    )
    assert r1.returncode == 0

    r2 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1.5",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(raw_audio),
        ],
        capture_output=True,
        check=False,
    )
    assert r2.returncode == 0

    job_id = "test_ffmpeg_job"
    job_manager._memory_jobs[job_id] = JobState(job_id=job_id, request={})

    merged_mp4 = tmp_path / "merged.mp4"
    await merge_video_and_audio(job_id, raw_video, raw_audio, merged_mp4, duration_sec=1.5)
    assert merged_mp4.exists() and merged_mp4.stat().st_size > 0

    probe = await probe_media_info(merged_mp4)
    codec_types = {s["codec_type"] for s in probe.get("streams", [])}
    assert codec_types == {"video", "audio"}

    # Test audio conversions across MP3, M4A, AAC, and WAV
    for fmt, kbps in (("mp3", 192), ("m4a", 128), ("aac", 128), ("wav", None)):
        out_audio = tmp_path / f"converted.{fmt}"
        await convert_audio_file(
            job_id,
            raw_audio,
            out_audio,
            output_format=fmt,
            bitrate_kbps=kbps,
            is_original_stream=False,
            duration_sec=1.5,
        )
        assert out_audio.exists() and out_audio.stat().st_size > 0


def test_selector_event_loop_ffmpeg_regression(tmp_path: Path):
    """Ensure FFmpeg merge & probe succeed inside SelectorEventLoop (Windows `uvicorn --reload`)."""
    ffmpeg = settings.resolved_ffmpeg
    raw_video = tmp_path / "sel_video.mp4"
    raw_audio = tmp_path / "sel_audio.m4a"

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1.0:size=320x180:rate=15",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(raw_video),
        ],
        capture_output=True,
        check=True,
    )
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1.0",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            str(raw_audio),
        ],
        capture_output=True,
        check=True,
    )

    job_id = "selector_loop_job"
    job_manager._memory_jobs[job_id] = JobState(job_id=job_id, request={})
    merged = tmp_path / "sel_merged.mp4"

    loop = asyncio.SelectorEventLoop()
    try:
        loop.run_until_complete(
            merge_video_and_audio(job_id, raw_video, raw_audio, merged, duration_sec=1.0)
        )
    finally:
        loop.close()

    assert merged.exists() and merged.stat().st_size > 0


# ---------------------------------------------------------------------------
# 5. FastAPI Endpoints & Signed Temp File Lifecycle
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_api_endpoints_and_signed_download_lifecycle():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Health check
        health = await client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["ffmpeg_available"] is True

        # Analyze validation errors
        bad = await client.post("/api/v1/analyze", json={"url": "https://vimeo.com/12345"})
        assert bad.status_code == 400
        assert bad.json()["error"]["code"] == "UNSUPPORTED_PLATFORM"

        # Analyze mocked platform response
        fake_info = {
            "id": "aqz-KE-bpKQ",
            "title": "Blender Open Movie Sample",
            "uploader": "Blender Foundation",
            "duration": 30,
            "thumbnail": "https://i.ytimg.com/vi/aqz-KE-bpKQ/hqdefault.jpg",
            "webpage_url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
            "formats": [
                {
                    "format_id": "18",
                    "url": "https://cdn.example/sample.mp4",
                    "ext": "mp4",
                    "width": 1280,
                    "height": 720,
                    "fps": 30,
                    "vcodec": "avc1",
                    "acodec": "mp4a",
                    "abr": 128,
                    "filesize": 5_242_880,
                }
            ],
        }
        with patch(
            "app.services.platforms.base.PlatformAdapter._extract_sync",
            return_value=fake_info,
        ):
            analyzed = await client.post(
                "/api/v1/analyze",
                json={"url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ"},
            )
            assert analyzed.status_code == 200
            body = analyzed.json()
            assert body["platform"] == "youtube"
            assert body["video_options"][0]["resolution_label"] == "720p HD"
            assert body["video_options"][0]["is_best_quality"] is True
            assert len(body["audio_options"]) > 0

        # Prepare a ready job in temp_dir and verify signed token enforcement
        job_id = "signed_dl_test"
        job_dir = settings.temp_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        sample_file = job_dir / "final_output.mp4"
        sample_file.write_bytes(b"\x00\x00\x00\x18ftypmp42testpayload")

        sig, exp = create_download_signature(job_id)
        job_manager._memory_jobs[job_id] = JobState(
            job_id=job_id,
            request={},
            stage="ready",
            progress_percent=100.0,
            status_text="Ready",
            output_path=str(sample_file),
            filename="Blender Open Movie Sample (720p HD).mp4",
            filesize_bytes=sample_file.stat().st_size,
            mime_type="video/mp4",
            download_url=f"/api/v1/downloads/{job_id}?token={sig}&expires={exp}",
            expires_at=exp,
        )

        # Reject tampered token
        denied = await client.get(f"/api/v1/downloads/{job_id}?token={'a' * 64}&expires={exp}")
        assert denied.status_code == 403

        # Accept valid signed token and verify Content-Disposition
        ok_dl = await client.get(f"/api/v1/downloads/{job_id}?token={sig}&expires={exp}")
        assert ok_dl.status_code == 200
        assert "Blender Open Movie Sample" in ok_dl.headers["content-disposition"]
        assert ok_dl.content == b"\x00\x00\x00\x18ftypmp42testpayload"

        # Contact endpoint
        contact = await client.post(
            "/api/v1/contact",
            json={
                "name": "Alex Rivera",
                "email": "alex@example.com",
                "category": "general",
                "message": "Testing the Balti support contact endpoint.",
            },
        )
        assert contact.status_code == 200
        assert contact.json()["ticket_id"].startswith("BLT-")

        # Verify automatic temp file TTL cleanup
        old_time = time.time() - 3600
        os.utime(sample_file, (old_time, old_time))
        os.utime(job_dir, (old_time, old_time))
        removed = sweep_expired_temp_files(ttl_seconds=60)
        assert removed >= 1
        assert not job_dir.exists()
