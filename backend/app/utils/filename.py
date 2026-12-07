"""Safe cross-platform filename generation and RFC 5987 Content-Disposition headers."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]+')
WHITESPACE_RE = re.compile(r"\s+")


def sanitize_filename(
    title: str | None,
    extension: str,
    *,
    suffix: str | None = None,
    max_stem_length: int = 140,
) -> str:
    """Build a safe, human-readable filename from the original video title."""
    ext = extension.lstrip(".").lower() or "mp4"
    raw = unicodedata.normalize("NFKC", (title or "").strip())

    # Replace illegal filesystem characters with space or hyphen
    cleaned = ILLEGAL_CHARS_RE.sub(" ", raw)
    cleaned = WHITESPACE_RE.sub(" ", cleaned).strip(" ._")

    if not cleaned:
        cleaned = "Balti Download"

    if len(cleaned) > max_stem_length:
        cleaned = cleaned[:max_stem_length].rstrip(" ._-")

    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}_media"

    if suffix:
        safe_suffix = ILLEGAL_CHARS_RE.sub("", suffix).strip()
        if safe_suffix:
            cleaned = f"{cleaned} ({safe_suffix})"

    return f"{cleaned}.{ext}"


def build_content_disposition(filename: str) -> str:
    """Create a browser-compatible Content-Disposition header for UTF-8 + ASCII fallback."""
    ascii_fallback = (
        unicodedata.normalize("NFKD", filename)
        .encode("ascii", "ignore")
        .decode("ascii")
        .replace('"', "")
        .strip()
    )
    if not ascii_fallback or ascii_fallback.startswith("."):
        ext = filename.rsplit(".", 1)[-1] if "." in filename else "bin"
        ascii_fallback = f"balti-download.{ext}"

    utf8_encoded = quote(filename, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}'
