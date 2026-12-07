"""Pydantic request and response schemas for the Balti API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


PlatformType = Literal["youtube", "facebook", "instagram"]
ContentSubtype = Literal["video", "short", "reel"]
AudioFormatType = Literal["mp3", "m4a", "wav", "aac"]
AudioBitrateType = Literal[64, 128, 192, 256, 320]
JobStage = Literal[
    "queued",
    "fetching",
    "merging",
    "converting",
    "ready",
    "failed",
    "cancelled",
]


class ErrorDetail(BaseModel):
    code: str
    title: str
    message: str
    hint: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="Supported video URL")


class VideoFormatOption(BaseModel):
    option_id: str
    format_id: str
    resolution_tier: int = Field(..., description="Canonical tier: 144..4320")
    resolution_label: str = Field(..., description="e.g. 1080p Full HD")
    dimensions: str | None = Field(None, description="e.g. 1920x1080 or 1080x1920")
    container: str = Field(..., description="e.g. MP4 or WEBM")
    video_codec: str | None = None
    fps: int | None = None
    filesize_bytes: int | None = None
    is_estimated_size: bool = False
    includes_audio: bool = True
    needs_audio_merge: bool = False
    is_best_quality: bool = False


class SourceAudioSummary(BaseModel):
    has_audio: bool
    codec: str | None = None
    container: str | None = None
    bitrate_kbps: int | None = None
    sample_rate_hz: int | None = None
    description: str


class AudioFormatOption(BaseModel):
    option_id: str
    source_format_id: str
    output_format: AudioFormatType
    output_format_label: str
    bitrate_kbps: int | None = Field(
        None, description="Target CBR bitrate in kbps, or None for lossless PCM WAV / native copy"
    )
    quality_label: str = Field(..., description="e.g. 128 kbps or Original (~129 kbps)")
    is_original_stream: bool = Field(
        False, description="True if extracted without lossy re-encoding"
    )
    exceeds_source_bitrate: bool = Field(
        False,
        description="True when target bitrate exceeds source bitrate (no quality gain)",
    )
    quality_notice: str
    filesize_bytes: int | None = None
    is_estimated_size: bool = True


class AnalyzeResponse(BaseModel):
    url: str
    canonical_url: str
    video_id: str
    platform: PlatformType
    platform_label: str
    content_type: ContentSubtype
    title: str
    creator: str
    duration_seconds: float | None = None
    thumbnail_url: str | None = None
    proxied_thumbnail_url: str | None = None
    license_info: str | None = None
    video_options: list[VideoFormatOption]
    source_audio: SourceAudioSummary
    audio_options: list[AudioFormatOption]
    platform_notice: str | None = None


class JobCreateRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    media_kind: Literal["video", "audio"]
    format_id: str = Field(..., min_length=1, max_length=128)
    container: str = Field("mp4", pattern=r"^(mp4|webm|mp3|m4a|wav|aac)$")
    needs_audio_merge: bool = False
    audio_bitrate_kbps: AudioBitrateType | None = None
    is_original_stream: bool = False
    title: str | None = Field(None, max_length=300)
    resolution_label: str | None = Field(None, max_length=64)


class JobStatusResponse(BaseModel):
    job_id: str
    stage: JobStage
    progress_percent: float = Field(0.0, ge=0.0, le=100.0)
    status_text: str
    speed_text: str | None = None
    eta_text: str | None = None
    filename: str | None = None
    filesize_bytes: int | None = None
    mime_type: str | None = None
    download_url: str | None = None
    expires_at: int | None = None
    error: ErrorDetail | None = None


class ContactRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    category: Literal["general", "bug_report", "copyright_dmca", "platform_feedback"] = "general"
    message: str = Field(..., min_length=10, max_length=4000)


class ContactResponse(BaseModel):
    ticket_id: str
    received_at: str
    message: str
