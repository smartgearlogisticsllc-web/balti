"""YouTube Videos & Shorts platform integration."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.errors import BaltiError, ErrorCode
from app.services.platforms.base import PlatformAdapter
from app.services.validator import DetectedLink


class YouTubeAdapter(PlatformAdapter):
    platform_name = "YouTube"

    async def check_compliance_and_enrich(
        self, detected: DetectedLink, info: dict[str, Any]
    ) -> dict[str, Any]:
        enrichment: dict[str, Any] = {
            "notice": "Ensure you have the creator's permission or Creative Commons rights before redistributing downloaded media."
        }

        video_id = detected.extracted_id or info.get("id")
        if settings.youtube_api_key and video_id:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        "https://www.googleapis.com/youtube/v3/videos",
                        params={
                            "part": "snippet,status",
                            "id": video_id,
                            "key": settings.youtube_api_key,
                        },
                    )
                    if resp.status_code == 200:
                        items = resp.json().get("items") or []
                        if items:
                            snippet = items[0].get("snippet") or {}
                            status = items[0].get("status") or {}
                            enrichment["title"] = snippet.get("title")
                            enrichment["creator"] = snippet.get("channelTitle")
                            yt_license = status.get("license")
                            if yt_license == "creativeCommon":
                                enrichment["license"] = "Creative Commons Attribution (CC BY)"
                            elif yt_license:
                                enrichment["license"] = "Standard YouTube License"
            except httpx.HTTPError:
                # Non-fatal enrichment failure; proceed with extracted stream metadata
                pass

        if settings.compliance_mode == "strict_api":
            lic = (enrichment.get("license") or str(info.get("license") or "")).lower()
            if "creative commons" not in lic and "cc" not in lic:
                raise BaltiError(
                    ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
                    "Strict API compliance mode is active: YouTube Data API v3 does not expose direct download endpoints for Standard YouTube License videos.",
                    hint="Only Creative Commons Attribution videos or creator-owned uploads are permitted in strict_api mode.",
                    status_code=403,
                )

        return enrichment
