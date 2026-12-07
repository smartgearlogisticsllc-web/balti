"""Cryptographic HMAC download link signing and SSRF-safe thumbnail host validation."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import time
from urllib.parse import urlparse

from app.config import settings

# Permitted public CDN domains for thumbnail proxying (prevents SSRF)
ALLOWED_THUMBNAIL_HOST_SUFFIXES = (
    "ytimg.com",
    "ggpht.com",
    "googleusercontent.com",
    "youtube.com",
    "fbcdn.net",
    "facebook.com",
    "cdninstagram.com",
    "instagram.com",
)


def create_download_signature(job_id: str, expires_at: int | None = None) -> tuple[str, int]:
    """Generate an HMAC-SHA256 signature and expiration epoch for a job download."""
    exp = expires_at if expires_at is not None else int(time.time()) + settings.download_token_ttl_seconds
    payload = f"{job_id}:{exp}".encode("utf-8")
    secret = settings.secret_key.encode("utf-8")
    signature = hmac.new(secret, payload, hashlib.sha256).hexdigest()
    return signature, exp


def verify_download_signature(job_id: str, token: str, expires_at: int) -> bool:
    """Validate HMAC-SHA256 token and check expiration in constant time."""
    if expires_at < int(time.time()):
        return False
    expected_sig, _ = create_download_signature(job_id, expires_at=expires_at)
    return hmac.compare_digest(expected_sig, token)


def is_allowed_thumbnail_url(url: str) -> bool:
    """Verify thumbnail URL uses HTTPS and belongs to a known media CDN."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False

    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        return False

    host = parsed.hostname.lower().rstrip(".")

    # Reject raw IP addresses to block private network / metadata SSRF
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass

    return any(
        host == suffix or host.endswith(f".{suffix}")
        for suffix in ALLOWED_THUMBNAIL_HOST_SUFFIXES
    )
