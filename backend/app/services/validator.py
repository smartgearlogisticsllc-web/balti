"""Strict URL validation and platform/content-type detection."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from app.errors import BaltiError, ErrorCode
from app.schemas import ContentSubtype, PlatformType

KNOWN_BARE_PREFIXES = (
    "youtube.com/",
    "www.youtube.com/",
    "m.youtube.com/",
    "youtu.be/",
    "facebook.com/",
    "www.facebook.com/",
    "m.facebook.com/",
    "fb.watch/",
    "instagram.com/",
    "www.instagram.com/",
    "m.instagram.com/",
)

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}

FACEBOOK_HOSTS = {
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "web.facebook.com",
    "fb.watch",
    "fb.com",
    "www.fb.com",
}

INSTAGRAM_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "m.instagram.com",
}

YT_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
IG_SHORTCODE_RE = re.compile(r"^[A-Za-z0-9_-]{5,48}$")


@dataclass(frozen=True)
class DetectedLink:
    original_url: str
    normalized_url: str
    platform: PlatformType
    platform_label: str
    content_type: ContentSubtype
    extracted_id: str | None = None


def detect_and_validate_url(raw_url: str) -> DetectedLink:
    """Validate URL syntax, reject SSRF/unsupported hosts, and classify platform + subtype."""
    candidate = (raw_url or "").strip()
    if not candidate:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Please paste a video URL to analyze.",
            hint="Supported platforms: YouTube (Videos & Shorts), Facebook (Videos & Reels), and Instagram (Videos & Reels).",
        )

    lower_candidate = candidate.lower()
    if any(lower_candidate.startswith(prefix) for prefix in KNOWN_BARE_PREFIXES):
        candidate = f"https://{candidate}"

    try:
        parsed = urlparse(candidate)
    except ValueError as exc:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "That doesn't look like a valid URL. Please paste a complete https:// video link.",
        ) from exc

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "That doesn't look like a valid video link. Make sure the URL starts with https://.",
            hint="Example: https://www.youtube.com/watch?v=...",
        )

    host = parsed.hostname.lower().rstrip(".")

    # Block raw IP addresses and local/internal hostnames (SSRF prevention)
    if host in ("localhost", "0.0.0.0") or "." not in host:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Local or incomplete hostnames are not valid video links.",
        )

    try:
        ipaddress.ip_address(host)
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Direct IP addresses are not supported. Paste a link from YouTube, Facebook, or Instagram.",
        )
    except ValueError:
        pass

    if host in YOUTUBE_HOSTS:
        return _validate_youtube(candidate, parsed, host)

    if host in FACEBOOK_HOSTS:
        return _validate_facebook(candidate, parsed, host)

    if host in INSTAGRAM_HOSTS:
        return _validate_instagram(candidate, parsed)

    raise BaltiError(
        ErrorCode.UNSUPPORTED_PLATFORM,
        f"Links from '{host}' are not supported by Balti.",
        hint="Balti supports YouTube (Videos & Shorts), Facebook (Videos & Reels), and Instagram (Videos & Reels).",
    )


def _validate_youtube(raw_url: str, parsed, host: str) -> DetectedLink:
    path_parts = [seg for seg in parsed.path.split("/") if seg]
    query = parse_qs(parsed.query)

    if host == "youtu.be":
        vid = path_parts[0] if path_parts else ""
        if not YT_VIDEO_ID_RE.match(vid):
            raise BaltiError(
                ErrorCode.INVALID_URL,
                "This shortened YouTube link is missing a valid 11-character video ID.",
            )
        return DetectedLink(
            original_url=raw_url,
            normalized_url=f"https://www.youtube.com/watch?v={vid}",
            platform="youtube",
            platform_label="YouTube Video",
            content_type="video",
            extracted_id=vid,
        )

    if len(path_parts) >= 2 and path_parts[0] == "shorts":
        vid = path_parts[1]
        if not YT_VIDEO_ID_RE.match(vid):
            raise BaltiError(
                ErrorCode.INVALID_URL,
                "This YouTube Shorts link does not contain a valid video ID.",
            )
        return DetectedLink(
            original_url=raw_url,
            normalized_url=f"https://www.youtube.com/shorts/{vid}",
            platform="youtube",
            platform_label="YouTube Short",
            content_type="short",
            extracted_id=vid,
        )

    if path_parts and path_parts[0] in ("embed", "v", "live") and len(path_parts) >= 2:
        vid = path_parts[1]
        if YT_VIDEO_ID_RE.match(vid):
            return DetectedLink(
                original_url=raw_url,
                normalized_url=f"https://www.youtube.com/watch?v={vid}",
                platform="youtube",
                platform_label="YouTube Video",
                content_type="video",
                extracted_id=vid,
            )

    if (not path_parts or path_parts[0] == "watch") and "v" in query:
        vid = query["v"][0]
        if YT_VIDEO_ID_RE.match(vid):
            return DetectedLink(
                original_url=raw_url,
                normalized_url=f"https://www.youtube.com/watch?v={vid}",
                platform="youtube",
                platform_label="YouTube Video",
                content_type="video",
                extracted_id=vid,
            )

    raise BaltiError(
        ErrorCode.INVALID_URL,
        "Please paste a direct YouTube video or Shorts URL rather than a channel, playlist, or homepage link.",
        hint="Supported examples: youtube.com/watch?v=... or youtube.com/shorts/...",
    )


def _validate_facebook(raw_url: str, parsed, host: str) -> DetectedLink:
    path_parts = [seg for seg in parsed.path.split("/") if seg]
    query = parse_qs(parsed.query)

    if host == "fb.watch":
        if not path_parts:
            raise BaltiError(
                ErrorCode.INVALID_URL,
                "This fb.watch link is incomplete and missing a video identifier.",
            )
        return DetectedLink(
            original_url=raw_url,
            normalized_url=raw_url,
            platform="facebook",
            platform_label="Facebook Video",
            content_type="video",
            extracted_id=path_parts[0],
        )

    # Reels: /reel/<id>, /reels/<id>, /share/r/<id>
    if len(path_parts) >= 2 and path_parts[0] in ("reel", "reels"):
        return DetectedLink(
            original_url=raw_url,
            normalized_url=f"https://www.facebook.com/reel/{path_parts[1]}",
            platform="facebook",
            platform_label="Facebook Reel",
            content_type="reel",
            extracted_id=path_parts[1],
        )

    if len(path_parts) >= 3 and path_parts[0] == "share" and path_parts[1] == "r":
        return DetectedLink(
            original_url=raw_url,
            normalized_url=raw_url,
            platform="facebook",
            platform_label="Facebook Reel",
            content_type="reel",
            extracted_id=path_parts[2],
        )

    # Videos: /watch?v=<id>, /<user>/videos/<id>, /video.php?v=<id>, /share/v/<id>
    if "v" in query and (not path_parts or path_parts[0] in ("watch", "video.php")):
        vid = query["v"][0]
        if vid:
            return DetectedLink(
                original_url=raw_url,
                normalized_url=raw_url,
                platform="facebook",
                platform_label="Facebook Video",
                content_type="video",
                extracted_id=vid,
            )

    if "videos" in path_parts:
        idx = path_parts.index("videos")
        if len(path_parts) > idx + 1:
            return DetectedLink(
                original_url=raw_url,
                normalized_url=raw_url,
                platform="facebook",
                platform_label="Facebook Video",
                content_type="video",
                extracted_id=path_parts[-1],
            )

    if len(path_parts) >= 3 and path_parts[0] == "share" and path_parts[1] == "v":
        return DetectedLink(
            original_url=raw_url,
            normalized_url=raw_url,
            platform="facebook",
            platform_label="Facebook Video",
            content_type="video",
            extracted_id=path_parts[2],
        )

    raise BaltiError(
        ErrorCode.INVALID_URL,
        "Please paste a direct Facebook Video or Reel URL rather than a profile or feed page.",
        hint="Supported examples: facebook.com/reel/..., facebook.com/watch/?v=..., or fb.watch/...",
    )


def _validate_instagram(raw_url: str, parsed) -> DetectedLink:
    path_parts = [seg for seg in parsed.path.split("/") if seg]

    # Support both /reel/<shortcode> and /<username>/reel/<shortcode>
    if len(path_parts) >= 2 and path_parts[0] in ("reel", "reels", "p", "tv"):
        kind = path_parts[0]
        shortcode = path_parts[1]
    elif len(path_parts) >= 3 and path_parts[1] in ("reel", "reels", "p", "tv"):
        kind = path_parts[1]
        shortcode = path_parts[2]
    else:
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "Please paste a direct Instagram Video or Reel URL rather than a profile or story link.",
            hint="Supported examples: instagram.com/reel/... or instagram.com/p/...",
        )

    if not IG_SHORTCODE_RE.match(shortcode):
        raise BaltiError(
            ErrorCode.INVALID_URL,
            "This Instagram URL does not contain a valid media shortcode.",
        )

    is_reel = kind in ("reel", "reels")
    canonical_kind = "reel" if is_reel else "p"
    return DetectedLink(
        original_url=raw_url,
        normalized_url=f"https://www.instagram.com/{canonical_kind}/{shortcode}/",
        platform="instagram",
        platform_label="Instagram Reel" if is_reel else "Instagram Video",
        content_type="reel" if is_reel else "video",
        extracted_id=shortcode,
    )
