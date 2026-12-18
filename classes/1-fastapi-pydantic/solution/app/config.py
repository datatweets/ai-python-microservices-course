"""App settings, read from FIELDASSIST_* environment variables or a .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting the service needs. Like a strongly typed `IOptions<T>` in .NET.

    FIELDASSIST_ACL_MODE=http sets `acl_mode`, FIELDASSIST_MAX_IMAGE_BYTES sets
    `max_image_bytes`, and so on. See `.env.example` for the full list.
    """

    model_config = SettingsConfigDict(env_prefix="FIELDASSIST_", env_file=".env", extra="ignore")

    app_name: str = "Field Diagnosis Assistant"
    environment: str = "dev"

    # The C# Anti-Corruption Layer (ACL). "fake" needs nothing running; "http" calls the mock.
    acl_mode: Literal["fake", "http"] = "fake"
    acl_base_url: str = "http://localhost:8080"
    acl_timeout_seconds: float = 2.0
    acl_max_attempts: int = 3

    # Upload and streaming limits.
    max_image_bytes: int = 5_000_000
    max_audio_bytes: int = 960_000  # 30 s of 16 kHz mono PCM16 (16_000 samples * 2 bytes * 30)
    max_audio_chunk_bytes: int = 32_000


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once and then cached (a singleton, like `AddSingleton`)."""
    return Settings()
