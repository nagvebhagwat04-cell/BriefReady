"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv

    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path, override=False)
except Exception:
    # dotenv is optional if env vars are supplied by the host
    pass


def _parse_origins(raw: str) -> list[str]:
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


def _parse_int(raw: str | None, default: int, minimum: int, maximum: int) -> int:
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class Settings:
    app_name: str = "BriefReady API"
    app_version: str = "1.0.0"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development").strip())
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    )
    allowed_origins: list[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    rate_limit_per_minute: int = field(
        default_factory=lambda: _parse_int(os.getenv("RATE_LIMIT_PER_MINUTE"), 30, 5, 300)
    )
    request_timeout_seconds: int = field(
        default_factory=lambda: _parse_int(os.getenv("REQUEST_TIMEOUT_SECONDS"), 45, 5, 120)
    )
    max_request_chars: int = field(
        default_factory=lambda: _parse_int(os.getenv("MAX_REQUEST_CHARS"), 5000, 100, 20000)
    )

    @property
    def is_ai_configured(self) -> bool:
        key = self.gemini_api_key
        return bool(key) and key != "your_gemini_api_key_here" and len(key) >= 10


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
