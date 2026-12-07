"""Application configuration powered by Pydantic Settings."""

from __future__ import annotations

import glob
import os
import secrets
import shutil
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


def _discover_binary(name: str, env_override: str | None = None) -> str:
    """Locate ffmpeg/ffprobe across standard PATH and Windows WinGet locations."""
    if env_override and Path(env_override).exists():
        return env_override

    found = shutil.which(name)
    if found:
        return found

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            os.path.join(local_app_data, "Microsoft", "WinGet", "Links", f"{name}.exe")
            if local_app_data
            else "",
            rf"C:\ffmpeg\bin\{name}.exe",
            rf"C:\ProgramData\chocolatey\bin\{name}.exe",
        ]
        for cand in candidates:
            if cand and Path(cand).exists():
                return cand
        if local_app_data:
            pattern = os.path.join(
                local_app_data,
                "Microsoft",
                "WinGet",
                "Packages",
                "*FFmpeg*",
                "**",
                "bin",
                f"{name}.exe",
            )
            matches = glob.glob(pattern, recursive=True)
            if matches:
                return matches[0]

    if name == "ffmpeg":
        try:
            import imageio_ffmpeg

            bundled = imageio_ffmpeg.get_ffmpeg_exe()
            if bundled and Path(bundled).exists():
                return bundled
        except Exception:
            pass

    return name


class Settings(BaseSettings):
    """Runtime settings for the Balti backend service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Balti API"
    app_env: Literal["development", "production", "test"] = "development"
    host: str = "0.0.0.0"
    port: int = 8000

    # Security & Signing
    secret_key: str = secrets.token_urlsafe(32)
    download_token_ttl_seconds: int = 1800  # 30 minutes for signed download URLs

    # CORS (credentials are not used; "*" allows Netlify/Vercel preview & custom domains seamlessly)
    cors_origins: list[str] = ["*"]

    # Storage & Lifecycle
    temp_dir: Path = Path(__file__).resolve().parent.parent / "temp_downloads"
    temp_file_ttl_seconds: int = 900  # Delete temp artifacts after 15 minutes
    cleanup_interval_seconds: int = 60
    max_concurrent_jobs: int = 3

    # Redis & Queue (automatically falls back to in-memory queue if unreachable/unset)
    redis_url: str | None = None
    use_external_worker: bool = False

    # Media Binaries
    ffmpeg_path: str | None = None
    ffprobe_path: str | None = None

    # Compliance & Platform API Keys (Optional)
    compliance_mode: Literal["standard", "strict_api"] = "standard"
    youtube_api_key: str | None = None
    meta_graph_token: str | None = None

    # Network timeouts
    extract_timeout_seconds: int = 35

    @property
    def resolved_ffmpeg(self) -> str:
        return _discover_binary("ffmpeg", self.ffmpeg_path)

    @property
    def resolved_ffprobe(self) -> str:
        return _discover_binary("ffprobe", self.ffprobe_path)


settings = Settings()
settings.temp_dir.mkdir(parents=True, exist_ok=True)
