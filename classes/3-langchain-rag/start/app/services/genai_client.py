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


def http_options(settings: Settings) -> types.HttpOptions:
    """Timeout, no SDK retries, and TLS that trusts the corporate CA."""
    context = ssl_context(settings)
    return types.HttpOptions(
        timeout=TIMEOUT_MS,
        retry_options=types.HttpRetryOptions(attempts=1),
        client_args={"verify": context},
        async_client_args={"verify": context},
    )


def build_genai_client(settings: Settings) -> genai.Client:
    """A Gemini client for AI Studio (google_api_key) or Vertex AI (google_use_vertex=True)."""
    options = http_options(settings)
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
