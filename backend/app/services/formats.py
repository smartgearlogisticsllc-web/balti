"""Dynamic video resolution and audio format inspection & mapping."""

from __future__ import annotations

import re
from typing import Any

from app.errors import BaltiError, ErrorCode
from app.schemas import (
    AudioBitrateType,
    AudioFormatOption,
    AudioFormatType,
    SourceAudioSummary,
    VideoFormatOption,
)

RESOLUTION_TIERS: dict[int, str] = {
    144: "144p",
    240: "240p",
    360: "360p",
    480: "480p",
    720: "720p HD",
    1080: "1080p Full HD",
    1440: "1440p 2K",
    2160: "2160p 4K",
    4320: "4320p 8K",
}

SORTED_TIERS = sorted(RESOLUTION_TIERS.keys())
AUDIO_BITRATES: tuple[AudioBitrateType, ...] = (64, 128, 192, 256, 320)
EXPLICIT_NOTE_RE = re.compile(r"\b(144|240|360|480|720|1080|1440|2160|4320)p\b", re.IGNORECASE)


def _clean_codec_name(raw_codec: str | None) -> str | None:
    if not raw_codec or raw_codec == "none":
        return None
    lowered = raw_codec.lower()
    if lowered.startswith(("avc1", "h264")):
        return "H.264"
    if lowered.startswith(("hev1", "hvc1", "hevc", "h265")):
        return "HEVC"
    if lowered.startswith("av01"):
        return "AV1"
    if lowered.startswith(("vp9", "vp09")):
        return "VP9"
    if lowered.startswith("mp4a"):
        return "AAC"
    if "opus" in lowered:
        return "Opus"
    if "vorbis" in lowered:
        return "Vorbis"
    if "mp3" in lowered:
        return "MP3"
    return raw_codec.split(".")[0].upper()


def _estimate_stream_bytes(fmt: dict[str, Any], duration: float | None) -> tuple[int | None, bool]:
    """Return (bytes, is_estimated) for a raw yt-dlp format entry."""
    exact = fmt.get("filesize")
    if isinstance(exact, (int, float)) and exact > 0:
        return int(exact), False

    approx = fmt.get("filesize_approx")
    if isinstance(approx, (int, float)) and approx > 0:
        return int(approx), True

    bitrate_kbps = fmt.get("tbr") or fmt.get("vbr") or fmt.get("abr")
    if isinstance(bitrate_kbps, (int, float)) and bitrate_kbps > 0 and duration and duration > 0:
        estimated = int((bitrate_kbps * 1000.0 / 8.0) * duration)
        return estimated, True

    return None, True


def _map_to_resolution_tier(fmt: dict[str, Any]) -> int | None:
    """Map stream dimensions / format_note to one of the 9 canonical resolution tiers."""
    note = str(fmt.get("format_note") or "")
    match = EXPLICIT_NOTE_RE.search(note)
    if match:
        val = int(match.group(1))
        if val in RESOLUTION_TIERS:
            return val

    width = fmt.get("width")
    height = fmt.get("height")
    if not isinstance(height, int) or height <= 0:
        return None

    if isinstance(width, int) and width > 0:
        if height > width:
            # Vertical 9:16 video (Shorts / Reels): e.g. 1080x1920 -> 1080p
            ref = width
        else:
            # Landscape or square: e.g. 1920x816 ultrawide -> 1080p
            ref = max(height, round(width * 9 / 16))
    else:
        ref = height

    # Snap to closest canonical tier within reasonable bounds
    closest = min(SORTED_TIERS, key=lambda tier: abs(tier - ref))
    if ref < 100 or ref > 5000:
        return None
    return closest


def extract_media_options(
    info: dict[str, Any],
) -> tuple[list[VideoFormatOption], SourceAudioSummary, list[AudioFormatOption]]:
    """Inspect raw yt-dlp metadata and build genuine Video and Audio download options."""
    raw_formats: list[dict[str, Any]] = info.get("formats") or []

    # Fallback when single-stream extractors place url directly on info dict
    if not raw_formats and info.get("url"):
        raw_formats = [
            {
                "format_id": str(info.get("format_id") or "0"),
                "url": info["url"],
                "ext": info.get("ext") or "mp4",
                "width": info.get("width"),
                "height": info.get("height") or 720,
                "fps": info.get("fps"),
                "vcodec": info.get("vcodec") or "h264",
                "acodec": info.get("acodec") or "mp4a",
                "filesize": info.get("filesize"),
                "filesize_approx": info.get("filesize_approx"),
                "tbr": info.get("tbr"),
            }
        ]

    if not raw_formats:
        raise BaltiError(
            ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
            "No downloadable media streams were exposed by the source platform.",
            status_code=422,
        )

    # Filter out DRM-encrypted, storyboard, or non-media entries
    usable_formats: list[dict[str, Any]] = []
    saw_drm = False
    for fmt in raw_formats:
        if fmt.get("has_drm") or "drm" in str(fmt.get("format_note") or "").lower():
            saw_drm = True
            continue
        ext = str(fmt.get("ext") or "").lower()
        vcodec = str(fmt.get("vcodec") or "")
        if ext == "mhtml" or vcodec == "images":
            continue
        if not fmt.get("url") and not fmt.get("manifest_url"):
            continue
        usable_formats.append(fmt)

    if not usable_formats:
        if saw_drm:
            raise BaltiError(
                ErrorCode.DRM_PROTECTED,
                "This video only provides DRM-encrypted streams. Balti does not bypass DRM protections.",
                status_code=403,
            )
        raise BaltiError(
            ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
            "No authorized, unencrypted streams are available for this video.",
            status_code=422,
        )

    duration = info.get("duration")
    duration_sec = float(duration) if isinstance(duration, (int, float)) and duration > 0 else None

    # Locate audio-only and muxed streams
    audio_only = [
        f
        for f in usable_formats
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")
    ]
    muxed_streams = [
        f
        for f in usable_formats
        if f.get("vcodec") not in (None, "none") and f.get("acodec") not in (None, "none")
    ]

    best_audio_fmt: dict[str, Any] | None = None
    if audio_only:
        best_audio_fmt = max(
            audio_only,
            key=lambda f: (
                1 if str(f.get("ext") or "").lower() == "m4a" else 0,
                float(f.get("abr") or f.get("tbr") or 0.0),
            ),
        )
    elif muxed_streams:
        best_audio_fmt = max(
            muxed_streams,
            key=lambda f: float(f.get("abr") or f.get("tbr") or 0.0),
        )

    source_has_audio = best_audio_fmt is not None
    best_audio_bytes, best_audio_est = (
        _estimate_stream_bytes(best_audio_fmt, duration_sec) if best_audio_fmt else (None, True)
    )

    # Build VideoFormatOptions grouped by canonical resolution tier
    best_by_tier: dict[int, tuple[tuple[int, int, int, float], dict[str, Any]]] = {}

    for fmt in usable_formats:
        vcodec = fmt.get("vcodec")
        if vcodec in (None, "none"):
            continue

        tier = _map_to_resolution_tier(fmt)
        if tier is None:
            continue

        ext = str(fmt.get("ext") or "mp4").lower()
        protocol = str(fmt.get("protocol") or "")
        has_native_audio = fmt.get("acodec") not in (None, "none")
        vcodec_clean = _clean_codec_name(str(vcodec))
        fps_val = int(round(fmt["fps"])) if isinstance(fmt.get("fps"), (int, float)) and fmt["fps"] > 0 else 0
        bitrate_val = float(fmt.get("vbr") or fmt.get("tbr") or 0.0)

        # Prefer direct progressive HTTP, H.264/MP4 compatibility, high FPS, and higher bitrate
        is_direct_http = 1 if protocol in ("https", "http") else 0
        is_h264_mp4 = 1 if (ext == "mp4" and vcodec_clean == "H.264") else 0
        prefer_muxed = 1 if (has_native_audio and tier <= 720) else 0
        score = (is_h264_mp4 + prefer_muxed, is_direct_http, fps_val, bitrate_val)

        existing = best_by_tier.get(tier)
        if existing is None or score > existing[0]:
            best_by_tier[tier] = (score, fmt)

    video_options: list[VideoFormatOption] = []
    for tier in sorted(best_by_tier.keys(), reverse=True):
        _, fmt = best_by_tier[tier]
        format_id = str(fmt.get("format_id") or "best")
        raw_ext = str(fmt.get("ext") or "mp4").lower()
        vcodec_clean = _clean_codec_name(str(fmt.get("vcodec") or ""))
        has_native_audio = fmt.get("acodec") not in (None, "none")
        needs_merge = (not has_native_audio) and source_has_audio

        # Output container: MP4 for universal playback unless native WebM without merge
        output_container = "MP4" if (raw_ext == "mp4" or needs_merge or raw_ext != "webm") else "WEBM"

        stream_bytes, is_est = _estimate_stream_bytes(fmt, duration_sec)
        total_bytes = stream_bytes
        total_estimated = is_est
        if needs_merge and stream_bytes is not None and best_audio_bytes is not None:
            total_bytes = stream_bytes + best_audio_bytes
            total_estimated = is_est or best_audio_est

        width = fmt.get("width")
        height = fmt.get("height")
        dims = f"{width}×{height}" if isinstance(width, int) and isinstance(height, int) else None
        fps_int = int(round(fmt["fps"])) if isinstance(fmt.get("fps"), (int, float)) and fmt["fps"] > 0 else None

        video_options.append(
            VideoFormatOption(
                option_id=f"video-{tier}-{format_id}",
                format_id=format_id,
                resolution_tier=tier,
                resolution_label=RESOLUTION_TIERS[tier],
                dimensions=dims,
                container=output_container,
                video_codec=vcodec_clean,
                fps=fps_int,
                filesize_bytes=total_bytes,
                is_estimated_size=total_estimated,
                includes_audio=has_native_audio or needs_merge,
                needs_audio_merge=needs_merge,
                is_best_quality=False,
            )
        )

    if video_options:
        video_options[0].is_best_quality = True

    # Build SourceAudioSummary & AudioFormatOptions
    if not source_has_audio or best_audio_fmt is None:
        source_summary = SourceAudioSummary(
            has_audio=False,
            description="This video does not include an audio track.",
        )
        return video_options, source_summary, []

    src_codec = _clean_codec_name(str(best_audio_fmt.get("acodec") or ""))
    src_ext = str(best_audio_fmt.get("ext") or "").lower() or None
    raw_abr = best_audio_fmt.get("abr")
    if not isinstance(raw_abr, (int, float)) or raw_abr <= 0:
        # Only fall back to tbr when audio-only stream
        if best_audio_fmt.get("vcodec") == "none" and isinstance(best_audio_fmt.get("tbr"), (int, float)):
            raw_abr = best_audio_fmt["tbr"]
        else:
            raw_abr = None

    src_kbps = int(round(raw_abr)) if raw_abr else None
    src_asr = best_audio_fmt.get("asr") if isinstance(best_audio_fmt.get("asr"), int) else None
    src_fmt_id = str(best_audio_fmt.get("format_id") or "bestaudio")

    parts = [p for p in (src_codec, f"~{src_kbps} kbps" if src_kbps else None, f"{src_asr // 1000:g} kHz" if src_asr else None) if p]
    src_desc = (
        f"Original source audio: {' · '.join(parts)}"
        if parts
        else "Original source audio stream detected (bitrate not reported by source)"
    )

    source_summary = SourceAudioSummary(
        has_audio=True,
        codec=src_codec,
        container=src_ext.upper() if src_ext else None,
        bitrate_kbps=src_kbps,
        sample_rate_hz=src_asr,
        description=src_desc,
    )

    audio_options: list[AudioFormatOption] = []

    # 1. Offer direct original stream copy when source is native M4A/AAC
    if best_audio_fmt.get("vcodec") == "none" and src_ext == "m4a":
        audio_options.append(
            AudioFormatOption(
                option_id=f"audio-orig-m4a-{src_fmt_id}",
                source_format_id=src_fmt_id,
                output_format="m4a",
                output_format_label="M4A (Original)",
                bitrate_kbps=src_kbps,
                quality_label=f"Original (~{src_kbps} kbps)" if src_kbps else "Original Stream",
                is_original_stream=True,
                exceeds_source_bitrate=False,
                quality_notice="Direct source audio stream — extracted without lossy re-encoding.",
                filesize_bytes=best_audio_bytes,
                is_estimated_size=best_audio_est,
            )
        )

    # 2. Converted lossy formats (MP3, M4A, AAC) across 64..320 kbps
    lossy_formats: tuple[tuple[AudioFormatType, str], ...] = (
        ("mp3", "MP3"),
        ("m4a", "M4A"),
        ("aac", "AAC"),
    )

    for fmt_key, fmt_label in lossy_formats:
        for kbps in AUDIO_BITRATES:
            exceeds = bool(src_kbps and kbps > src_kbps + 12)
            if exceeds and src_kbps:
                notice = (
                    f"Converted from ~{src_kbps} kbps {src_codec or 'source'} — "
                    "higher bitrate increases file size without improving original audio quality."
                )
            elif src_kbps:
                notice = f"Transcoded via FFmpeg from ~{src_kbps} kbps {src_codec or 'source'} audio."
            else:
                notice = "Transcoded via FFmpeg from the original source audio track."

            est_bytes = (
                int((kbps * 1000.0 / 8.0) * duration_sec)
                if duration_sec and duration_sec > 0
                else None
            )

            audio_options.append(
                AudioFormatOption(
                    option_id=f"audio-{fmt_key}-{kbps}",
                    source_format_id=src_fmt_id,
                    output_format=fmt_key,
                    output_format_label=fmt_label,
                    bitrate_kbps=kbps,
                    quality_label=f"{kbps} kbps",
                    is_original_stream=False,
                    exceeds_source_bitrate=exceeds,
                    quality_notice=notice,
                    filesize_bytes=est_bytes,
                    is_estimated_size=True,
                )
            )

    # 3. Uncompressed WAV output option
    wav_est_bytes = (
        int(176400 * duration_sec) if duration_sec and duration_sec > 0 else None
    )  # 44.1 kHz 16-bit stereo = 176.4 KB/s
    wav_notice = (
        f"Uncompressed 16-bit PCM WAV decoded from ~{src_kbps} kbps {src_codec or 'source'}. "
        "Useful for editing software; does not restore frequencies lost in source compression."
        if src_kbps
        else "Uncompressed 16-bit PCM WAV decoded from source audio. Does not improve original source fidelity."
    )
    audio_options.append(
        AudioFormatOption(
            option_id="audio-wav-pcm",
            source_format_id=src_fmt_id,
            output_format="wav",
            output_format_label="WAV",
            bitrate_kbps=None,
            quality_label="Uncompressed PCM (1411 kbps)",
            is_original_stream=False,
            exceeds_source_bitrate=True,
            quality_notice=wav_notice,
            filesize_bytes=wav_est_bytes,
            is_estimated_size=True,
        )
    )

    return video_options, source_summary, audio_options
