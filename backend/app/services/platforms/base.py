"""Base platform adapter implementing unauthenticated, DRM-respecting metadata inspection."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any
from urllib.parse import quote

import yt_dlp
from yt_dlp.utils import DownloadError, ExtractorError

from app.config import settings
from app.errors import BaltiError, ErrorCode, classify_extractor_error
from app.schemas import AnalyzeResponse
from app.services.formats import extract_media_options
from app.services.validator import DetectedLink
from app.utils.security import is_allowed_thumbnail_url


class _SilentLogger:
    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


class PlatformAdapter(ABC):
    """Base interface for platform-specific media inspection."""

    platform_name: str = "Platform"

    @abstractmethod
    async def check_compliance_and_enrich(
        self, detected: DetectedLink, info: dict[str, Any]
    ) -> dict[str, Any]:
        """Perform platform-specific policy checks or official API enrichment."""

    def _build_ydl_opts(self) -> dict[str, Any]:
        return {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "socket_timeout": settings.extract_timeout_seconds,
            "nocheckcertificate": False,
            # Never inject user cookies, bypass age-gates, or circumvent DRM
            "age_limit": None,
            "allow_unplayable_formats": False,
            "logger": _SilentLogger(),
            "ffmpeg_location": settings.resolved_ffmpeg,
        }

    def _extract_sync(self, url: str) -> dict[str, Any]:
        opts = self._build_ydl_opts()
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except (DownloadError, ExtractorError) as exc:
            raise classify_extractor_error(str(exc), self.platform_name) from exc
        except BaltiError:
            raise
        except Exception as exc:
            raise classify_extractor_error(str(exc), self.platform_name) from exc

        if not info:
            raise BaltiError(
                ErrorCode.VIDEO_UNAVAILABLE,
                f"No metadata could be retrieved for this {self.platform_name} link.",
                status_code=404,
            )

        # If a multi-entry container is returned, select first valid entry
        if "entries" in info and isinstance(info["entries"], list):
            entries = [e for e in info["entries"] if e]
            if not entries:
                raise BaltiError(
                    ErrorCode.VIDEO_UNAVAILABLE,
                    f"No playable video was found inside this {self.platform_name} post.",
                    status_code=404,
                )
            info = entries[0]

        if info.get("is_live"):
            raise BaltiError(
                ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
                "Active live streams cannot be downloaded while broadcasting.",
                hint="Wait until the live broadcast ends and is archived as a public video.",
                status_code=422,
            )

        availability = str(info.get("availability") or "").lower()
        if availability in ("private", "premium_only", "subscriber_only", "needs_auth"):
            raise BaltiError(
                ErrorCode.PRIVATE_OR_RESTRICTED,
                f"This {self.platform_name} video is restricted ({availability.replace('_', ' ')}).",
                hint="Balti only processes publicly accessible media and does not bypass access controls.",
                status_code=403,
            )

        return info

    async def analyze(self, detected: DetectedLink) -> AnalyzeResponse:
        info = await asyncio.to_thread(self._extract_sync, detected.normalized_url)
        enrichment = await self.check_compliance_and_enrich(detected, info)

        video_options, source_audio, audio_options = extract_media_options(info)
        if not video_options and not audio_options:
            raise BaltiError(
                ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
                f"No downloadable video or audio formats were found for this {detected.platform_label}.",
                status_code=422,
            )

        thumb = enrichment.get("thumbnail") or info.get("thumbnail")
        proxied_thumb: str | None = None
        if isinstance(thumb, str) and is_allowed_thumbnail_url(thumb):
            proxied_thumb = f"/api/v1/proxy/thumbnail?url={quote(thumb, safe='')}"

        duration_raw = info.get("duration")
        duration_sec = (
            float(duration_raw)
            if isinstance(duration_raw, (int, float)) and duration_raw > 0
            else None
        )

        title = (
            enrichment.get("title")
            or info.get("title")
            or info.get("description", "")[:80]
            or f"{detected.platform_label} {detected.extracted_id or ''}".strip()
        )
        creator = (
            enrichment.get("creator")
            or info.get("uploader")
            or info.get("channel")
            or info.get("creator")
            or info.get("uploader_id")
            or "Unknown Creator"
        )

        return AnalyzeResponse(
            url=detected.original_url,
            canonical_url=info.get("webpage_url") or detected.normalized_url,
            video_id=str(info.get("id") or detected.extracted_id or "media"),
            platform=detected.platform,
            platform_label=detected.platform_label,
            content_type=detected.content_type,
            title=str(title).strip(),
            creator=str(creator).strip(),
            duration_seconds=duration_sec,
            thumbnail_url=thumb,
            proxied_thumbnail_url=proxied_thumb,
            license_info=enrichment.get("license") or info.get("license"),
            video_options=video_options,
            source_audio=source_audio,
            audio_options=audio_options,
            platform_notice=enrichment.get("notice"),
        )
