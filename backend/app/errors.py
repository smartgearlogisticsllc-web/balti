"""Structured domain errors for Balti with user-friendly messages."""

from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    INVALID_URL = "INVALID_URL"
    UNSUPPORTED_PLATFORM = "UNSUPPORTED_PLATFORM"
    PRIVATE_OR_RESTRICTED = "PRIVATE_OR_RESTRICTED"
    VIDEO_UNAVAILABLE = "VIDEO_UNAVAILABLE"
    DRM_PROTECTED = "DRM_PROTECTED"
    SOURCE_DOWNLOAD_UNAVAILABLE = "SOURCE_DOWNLOAD_UNAVAILABLE"
    NETWORK_ERROR = "NETWORK_ERROR"
    CONVERSION_FAILED = "CONVERSION_FAILED"
    JOB_NOT_FOUND = "JOB_NOT_FOUND"
    JOB_CANCELLED = "JOB_CANCELLED"
    INVALID_TOKEN = "INVALID_TOKEN"
    RATE_LIMITED = "RATE_LIMITED"


class BaltiError(Exception):
    """Domain exception carrying an ErrorCode, HTTP status, title, message, and hint."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        title: str | None = None,
        hint: str | None = None,
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.title = title or DEFAULT_TITLES.get(code, "Request Failed")
        self.hint = hint
        self.status_code = status_code


DEFAULT_TITLES: dict[ErrorCode, str] = {
    ErrorCode.INVALID_URL: "Invalid Video Link",
    ErrorCode.UNSUPPORTED_PLATFORM: "Unsupported Platform",
    ErrorCode.PRIVATE_OR_RESTRICTED: "Private or Restricted Video",
    ErrorCode.VIDEO_UNAVAILABLE: "Video Unavailable",
    ErrorCode.DRM_PROTECTED: "DRM-Protected Media",
    ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE: "Download Unavailable from Source",
    ErrorCode.NETWORK_ERROR: "Network Connection Failure",
    ErrorCode.CONVERSION_FAILED: "Media Processing Failed",
    ErrorCode.JOB_NOT_FOUND: "Download Session Expired",
    ErrorCode.JOB_CANCELLED: "Download Cancelled",
    ErrorCode.INVALID_TOKEN: "Expired or Invalid Download Link",
    ErrorCode.RATE_LIMITED: "Temporarily Rate-Limited by Source",
}


def classify_extractor_error(raw_message: str, platform_label: str) -> BaltiError:
    """Translate raw yt-dlp / platform HTTP errors into clear, honest BaltiErrors."""
    lowered = raw_message.lower()

    if any(
        term in lowered
        for term in (
            "drm",
            "widevine",
            "playready",
            "fairplay",
            "encrypted media",
            "known to use drm",
        )
    ):
        return BaltiError(
            ErrorCode.DRM_PROTECTED,
            f"This {platform_label} video is protected by Digital Rights Management (DRM). "
            "Balti respects content protection boundaries and does not bypass DRM.",
            hint="Only unencrypted, publicly accessible media streams can be processed.",
            status_code=403,
        )

    if any(
        term in lowered
        for term in (
            "private video",
            "is private",
            "sign in to confirm",
            "login required",
            "logged-in",
            "you must log in",
            "authentication",
            "members-only",
            "subscribers only",
            "age-restricted",
            "confirm your age",
            "not made this video available in your country",
            "geo-restricted",
            "registered users",
            "cookies",
        )
    ):
        return BaltiError(
            ErrorCode.PRIVATE_OR_RESTRICTED,
            f"This {platform_label} post requires authentication, age verification, or private access permissions.",
            hint=(
                f"Balti only processes publicly accessible {platform_label} links without bypassing "
                "login walls or privacy restrictions. Verify that the post is public."
            ),
            status_code=403,
        )

    if any(
        term in lowered
        for term in (
            "video unavailable",
            "has been removed",
            "deleted",
            "does not exist",
            "404",
            "not found",
            "account associated with this video has been terminated",
            "this content isn't available",
            "sorry, this page isn't available",
            "post isn't available",
        )
    ):
        return BaltiError(
            ErrorCode.VIDEO_UNAVAILABLE,
            f"This {platform_label} video could not be found. It may have been deleted, expired, or made unavailable by the creator.",
            hint="Double-check the URL in your browser to confirm the video still exists.",
            status_code=404,
        )

    if any(
        term in lowered
        for term in (
            "timed out",
            "timeout",
            "name or service not known",
            "getaddrinfo failed",
            "failed to resolve",
            "network is unreachable",
            "connection reset",
            "connection refused",
            "temporary failure in name resolution",
        )
    ):
        return BaltiError(
            ErrorCode.NETWORK_ERROR,
            f"Could not reach {platform_label} servers to inspect this link.",
            hint="Check your internet connection and try again in a few moments.",
            status_code=502,
        )

    if "429" in lowered or "too many requests" in lowered or "rate-limit" in lowered:
        return BaltiError(
            ErrorCode.RATE_LIMITED,
            f"{platform_label} temporarily rate-limited unauthenticated media inspection requests.",
            hint="Please wait a minute and try analyzing the link again.",
            status_code=429,
        )

    return BaltiError(
        ErrorCode.SOURCE_DOWNLOAD_UNAVAILABLE,
        f"{platform_label} did not expose an authorized, publicly downloadable stream for this link.",
        hint=(
            f"Some {platform_label} posts restrict direct media delivery or require official creator API "
            "permissions. Balti never displays simulated or fake download options."
        ),
        status_code=422,
    )
