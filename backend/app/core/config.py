"""Runtime configuration. Every limit can be overridden with a PM_* environment variable."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw else default


def _path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).resolve() if raw else default


def _loopback_url(name: str, default: str) -> str:
    """The optional LLM must stay on this machine: refuse any non-loopback address."""
    url = os.environ.get(name) or default
    if urlparse(url).hostname not in LOOPBACK_HOSTS:
        raise ValueError(f"{name} must point to a loopback address; analysed content never leaves this machine")
    return url.rstrip("/")


@dataclass(frozen=True)
class Settings:
    host: str = field(default_factory=lambda: os.environ.get("PM_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _int("PM_PORT", 8765))
    dev_origin_port: int = field(default_factory=lambda: _int("PM_DEV_PORT", 5173))
    packaged: bool = field(default_factory=lambda: os.environ.get("PM_PACKAGED") == "1")  # set by app.desktop
    data_dir: Path = field(default_factory=lambda: _path("PM_DATA_DIR", REPO_DIR / "data"))
    models_dir: Path = field(default_factory=lambda: _path("PM_MODELS_DIR", BACKEND_DIR / "models"))
    frontend_dist: Path = field(default_factory=lambda: _path("PM_FRONTEND_DIST", REPO_DIR / "frontend" / "dist"))
    ocr_threads: int = field(default_factory=lambda: _int("PM_OCR_THREADS", min(4, os.cpu_count() or 1)))
    ollama_url: str = field(default_factory=lambda: _loopback_url("PM_OLLAMA_URL", "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: os.environ.get("PM_OLLAMA_MODEL", ""))
    llm_timeout_s: int = field(default_factory=lambda: _int("PM_LLM_TIMEOUT", 90))

    max_image_bytes: int = field(default_factory=lambda: _int("PM_MAX_IMAGE_MB", 25) * 1024 * 1024)
    max_image_pixels: int = field(default_factory=lambda: _int("PM_MAX_IMAGE_MP", 40) * 1_000_000)
    max_text_chars: int = field(default_factory=lambda: _int("PM_MAX_TEXT_CHARS", 200_000))
    max_video_bytes: int = field(default_factory=lambda: _int("PM_MAX_VIDEO_MB", 300) * 1024 * 1024)
    max_video_seconds: int = field(default_factory=lambda: _int("PM_MAX_VIDEO_SECONDS", 180))
    max_video_pixels: int = field(default_factory=lambda: _int("PM_MAX_VIDEO_MP", 9) * 1_000_000)
    analysis_timeout_s: int = field(default_factory=lambda: _int("PM_ANALYSIS_TIMEOUT", 180))
    job_ttl_s: int = field(default_factory=lambda: _int("PM_JOB_TTL", 1800))

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"


settings = Settings()
