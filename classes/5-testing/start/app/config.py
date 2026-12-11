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

    # ---- Class 3: the LLM (LangChain + Gemini) and the RAG pipeline ----
    # recorded = replay real Gemini answers from data/recordings/rag (no API calls, the default);
    # fake = FakeDiagnosisLLM, deterministic and extractive; gemini = live calls (costs money).
    llm_provider: Literal["fake", "recorded", "gemini"] = "recorded"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_max_output_tokens: int = 512
    llm_timeout_seconds: float = 20.0
    # Price per million tokens, for the estCostUsd number. PLACEHOLDERS, NOT CONFIRMED: these
    # are Gemini 2.5 Flash-Lite list prices. Confirm gemini-3.5-flash-lite's price before quoting.
    llm_input_usd_per_million: float = 0.10
    llm_output_usd_per_million: float = 0.40
    # How many chunks the retriever hands to the model.
    rag_top_k: int = 5
    # Abstain when no retrieved chunk is at least this similar to the question (cosine
    # similarity, Gemini vectors). Tuned on the golden set: see app/eval/rag_eval.py.
    abstain_score_threshold: float = 0.64
    # The same rule when the question was embedded locally (local-fallback): other scale.
    abstain_local_score_threshold: float = 0.12
    # Where recordings live. None = data/recordings/rag in the course data folder.
    recordings_dir: str | None = None

    # ---- Class 4: vision, voice and the Redis semantic cache ----
    # The vision, speech-to-text and text-to-speech providers follow `llm_provider`:
    # recorded (default, no API calls), fake (deterministic) or gemini (live, costs money).
    vision_model: str = "gemini-3.5-flash-lite"
    stt_model: str = "gemini-3.5-flash-lite"
    tts_model: str = "gemini-3.8-flash-lite-tts"  # needs api_version="v1beta"
    tts_voice: str = "Kore"
    live_model: str = "gemini-3.8-live"  # the trainer's Gemini Live demo only
    # Photos are downscaled so the longest side is at most this many pixels before upload.
    image_max_side: int = 1024
    # Below this confidence a rack check says "cannot_tell" instead of guessing.
    vision_min_confidence: float = 0.6
    vision_max_output_tokens: int = 400
    # Capstone: what the model sees at each port (4 ports with boxes is about 300 tokens).
    ports_max_output_tokens: int = 800
    stt_max_output_tokens: int = 200
    # Spoken answers are short: at most this many words (cost rule 5).
    tts_max_words: int = 40
    # Client timeout for one vision, STT or TTS call (TTS is the slowest).
    multimodal_timeout_seconds: float = 30.0
    # Redis (start it with `make redis-up`). The cache is optional: if Redis is down,
    # /diagnose still answers, with the header X-Cache: bypass.
    redis_url: str = "redis://localhost:6379/0"
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600
    # Cosine DISTANCE (0 = same direction). A cached answer is reused when the new
    # question is at most this far away. Tuned on paraphrases: see app/services/cache.py.
    cache_semantic_threshold: float = 0.12
    # Which header carries the tenant id. Missing header = tenant "default".
    tenant_header: str = "X-Tenant-ID"


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once and then cached (a singleton, like `AddSingleton`)."""
    return Settings()
