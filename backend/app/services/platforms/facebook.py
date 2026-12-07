"""Facebook Videos & Reels platform integration."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.errors import BaltiError, ErrorCode
from app.services.platforms.base import PlatformAdapter
from app.services.validator import DetectedLink


class FacebookAdapter(PlatformAdapter):
    platform_name = "Facebook"

    async def analyze(self, detected: DetectedLink):
        try:
            return await super().analyze(detected)
        except BaltiError as exc:
            if exc.code in (ErrorCode.PRIVATE_OR_RESTRICTED, ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE):
                raise BaltiError(
                    exc.code,
                    exc.message,
                    title=exc.title,
                    hint=(
                        "Facebook only exposes unauthenticated media streams for public videos and Reels. "
                        "Posts restricted to logged-in users, groups, or age-gated audiences cannot be downloaded."
                    ),
                    status_code=exc.status_code,
                ) from exc
            raise

    async def check_compliance_and_enrich(
        self, detected: DetectedLink, info: dict[str, Any]
    ) -> dict[str, Any]:
        enrichment: dict[str, Any] = {
            "notice": "Public Facebook stream inspected without authentication. Respect creator copyright when saving offline."
        }

        if settings.meta_graph_token and detected.extracted_id:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(
                        "https://graph.facebook.com/v20.0/oembed_video",
                        params={
                            "url": detected.normalized_url,
                            "access_token": settings.meta_graph_token,
                        },
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if data.get("author_name"):
                            enrichment["creator"] = data["author_name"]
            except httpx.HTTPError:
                pass

        return enrichment
