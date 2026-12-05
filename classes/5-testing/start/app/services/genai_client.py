"""One factory for the Gemini client: AI Studio key by default, Vertex AI when configured.

Cost rule (ARCHITECTURE §9): every call has a timeout, and the SDK's own retries are
switched off (attempts=1). Its default silent retries can hang a class for minutes; we
retry 429s ourselves, briefly and visibly.
"""

from __future__ import annotations

from google import genai
from google.genai import types

from app.config import Settings
from app.errors import EmbeddingServiceUnavailableError
from app.tls import ssl_context

TIMEOUT_MS = 20_000  # 20 s per HTTP call


def http_options(
    settings: Settings, *, timeout_ms: int = TIMEOUT_MS, api_version: str | None = None
) -> types.HttpOptions:
    """Timeout, no SDK retries, and TLS that trusts the corporate CA.

    Class 4: the text-to-speech model is only served on api_version="v1beta".
    """
    context = ssl_context(settings)
    return types.HttpOptions(
        timeout=timeout_ms,
        api_version=api_version,
        retry_options=types.HttpRetryOptions(attempts=1),
        client_args={"verify": context},
        async_client_args={"verify": context},
    )


def build_genai_client(
    settings: Settings, *, timeout_ms: int = TIMEOUT_MS, api_version: str | None = None
) -> genai.Client:
    """A Gemini client for AI Studio (google_api_key) or Vertex AI (google_use_vertex=True)."""
    options = http_options(settings, timeout_ms=timeout_ms, api_version=api_version)
    if settings.google_use_vertex:
        if not settings.google_cloud_project:
            raise EmbeddingServiceUnavailableError(
                "FIELDASSIST_GOOGLE_USE_VERTEX=true needs FIELDASSIST_GOOGLE_CLOUD_PROJECT."
            )
        # Credentials come from ADC: `gcloud auth application-default login`.
        return genai.Client(
            vertexai=True,
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            http_options=options,
        )
    if settings.google_api_key is None:
        raise EmbeddingServiceUnavailableError(
            "No Gemini key: set FIELDASSIST_GOOGLE_API_KEY in .env, or use "
            "FIELDASSIST_EMBEDDING_PROVIDER=precomputed (no key needed)."
        )
    return genai.Client(api_key=settings.google_api_key.get_secret_value(), http_options=options)
