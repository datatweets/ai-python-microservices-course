"""App settings, read from FIELDASSIST_* environment variables or a .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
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

    # ---- Class 2: knowledge index (Postgres + pgvector) and embeddings ----
    database_url: str = "postgresql://course:course@localhost:5432/knowledge"
    # precomputed = shipped Gemini vectors + the query cache (no API calls, the default);
    # local = hashed bag-of-words on your machine; gemini = live Gemini API calls.
    embedding_provider: Literal["local", "precomputed", "gemini"] = "precomputed"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    # Where data/ lives (manuals, legacy DB, logs, embeddings). None = search upward for it.
    data_dir: str | None = None

    # ---- Gemini access (Class 2 embeddings, Class 3 chat) ----
    # SecretStr hides the value in logs and repr(): Settings(...) prints '**********'.
    google_api_key: SecretStr | None = None
    google_use_vertex: bool = False  # True = Vertex AI with ADC credentials instead of a key
    google_cloud_project: str | None = None
    google_cloud_location: str = "us-central1"
    # Corporate TLS inspection: path to a root CA bundle, used if the OS store is not enough.
    ca_bundle: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once and then cached (a singleton, like `AddSingleton`)."""
    return Settings()
