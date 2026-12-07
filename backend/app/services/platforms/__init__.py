"""Platform-specific media integration adapters."""

from app.services.platforms.base import PlatformAdapter
from app.services.platforms.facebook import FacebookAdapter
from app.services.platforms.instagram import InstagramAdapter
from app.services.platforms.youtube import YouTubeAdapter
from app.services.validator import DetectedLink


def get_platform_adapter(detected: DetectedLink) -> PlatformAdapter:
    if detected.platform == "youtube":
        return YouTubeAdapter()
    if detected.platform == "facebook":
        return FacebookAdapter()
    if detected.platform == "instagram":
        return InstagramAdapter()
    raise ValueError(f"Unsupported platform: {detected.platform}")


__all__ = [
    "PlatformAdapter",
    "YouTubeAdapter",
    "FacebookAdapter",
    "InstagramAdapter",
    "get_platform_adapter",
]
