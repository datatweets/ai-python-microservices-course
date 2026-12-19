"""App settings, read from FIELDASSIST_* environment variables or a .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Self

from pydantic import SecretStr, model_validator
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

    # ---- Day 2: knowledge index (Postgres + pgvector) and embeddings ----
    database_url: str = "postgresql://course:course@localhost:5432/knowledge"
    # precomputed = shipped Gemini vectors + the query cache (no API calls, the default);
    # local = hashed bag-of-words on your machine; gemini = live Gemini API calls.
    embedding_provider: Literal["local", "precomputed", "gemini"] = "precomputed"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    # Where data/ lives (manuals, legacy DB, logs, embeddings). None = search upward for it.
    data_dir: str | None = None

    # ---- Gemini access (Day 2 embeddings, Day 3 chat) ----
    # SecretStr hides the value in logs and repr(): Settings(...) prints '**********'.
    google_api_key: SecretStr | None = None
    google_use_vertex: bool = False  # True = Vertex AI with ADC credentials instead of a key
    google_cloud_project: str | None = None
    google_cloud_location: str = "us-central1"
    # Corporate TLS inspection: path to a root CA bundle, used if the OS store is not enough.
    ca_bundle: str | None = None

    # ---- Day 3: the LLM (LangChain + Gemini) and the RAG pipeline ----
    # recorded = replay real Gemini answers from data/recordings/rag (no API calls, the default);
    # fake = FakeDiagnosisLLM, deterministic and extractive; gemini = live calls (costs money).
    llm_provider: Literal["fake", "recorded", "gemini"] = "recorded"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_max_output_tokens: int = 1024  # live answers with long citation ids reach about 500
    llm_timeout_seconds: float = 20.0
    # Dollars per million tokens, for estCostUsd and the live-call log. gemini-3.5-flash-lite,
    # paid tier (Google AI Studio pricing page, checked 2026-12-19). The same price covers
    # text, image and audio input, so vision and speech-to-text use it too. Output includes
    # thinking tokens. Prices change: check before you quote them.
    llm_input_usd_per_million: float = 0.30
    llm_output_usd_per_million: float = 2.50
    # gemini-3.8-flash-lite-tts from 1 January 2027 (until then $0.50 and $6.00): text in,
    # audio out. 10 s of speech is about 250 output tokens, so about $0.003.
    tts_input_usd_per_million: float = 1.00
    tts_output_usd_per_million: float = 12.00
    # How many chunks the retriever hands to the model.
    rag_top_k: int = 5
    # Abstain when no retrieved chunk is at least this similar to the question (cosine
    # similarity, Gemini vectors). Tuned on the golden set: see app/eval/rag_eval.py.
    abstain_score_threshold: float = 0.64
    # The same rule when the question was embedded locally (local-fallback): other scale.
    abstain_local_score_threshold: float = 0.12
    # Where recordings live. None = data/recordings/rag in the course data folder.
    recordings_dir: str | None = None

    # ---- Day 4: vision, voice and the Redis semantic cache ----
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
    # Day 5: a rack photo whose shorter side has fewer pixels than this is too small to
    # read the port labels, so it gets "need_clearer_photo" without a model call.
    min_photo_side: int = 600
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

    @model_validator(mode="after")
    def live_questions_get_live_embeddings(self) -> Self:
        """Live mode embeds each new question live too (about $0.000003 a question).

        The shipped vectors only know the questions asked before. A new question would fall
        back to rough local vectors and find worse sources. Set FIELDASSIST_EMBEDDING_PROVIDER
        yourself to choose otherwise.
        """
        if self.llm_provider == "gemini" and "embedding_provider" not in self.model_fields_set:
            self.embedding_provider = "gemini"
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once and then cached (a singleton, like `AddSingleton`)."""
    return Settings()
