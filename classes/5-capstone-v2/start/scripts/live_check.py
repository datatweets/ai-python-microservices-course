"""Is the live model ready? `make live-check`. Free: it looks the models up, it asks nothing.

1. Your .env has a key (the key itself is never printed).
2. Gemini accepts the key and knows the chat, speech and text-to-speech models.
3. The prices this course uses, so you know what live steps cost.
"""

from __future__ import annotations

import sys

from app.config import Settings
from app.errors import EmbeddingServiceUnavailableError
from app.services.genai_client import build_genai_client


def main() -> int:
    """Print a ✔/✘ list; exit 1 if live mode can't work."""
    settings = Settings()  # reads .env
    print("Live check (free: no answer is generated)\n")
    if settings.google_api_key is None and not settings.google_use_vertex:
        print(
            "  ✘ No key: add FIELDASSIST_GOOGLE_API_KEY=... to .env (the trainer gives it to you)."
        )
        return 1
    print("  ✔ .env has a key (not shown)")
    try:
        # Text-to-speech models are only served on the v1beta API.
        for model, version in ((settings.llm_model, None), (settings.tts_model, "v1beta")):
            client = build_genai_client(settings, api_version=version)
            found = client.models.get(model=model)
            print(f"  ✔ Gemini knows {(found.name or model).removeprefix('models/')}")
    except EmbeddingServiceUnavailableError as exc:
        print(f"  ✘ {exc}")
        return 1
    except Exception as exc:  # a wrong key, a proxy, no network
        message = getattr(exc, "message", None) or str(exc)
        print(f"  ✘ Gemini didn't accept the call: {message[:160]}")
        print("    Check the key in .env, and the proxy settings in SETUP.md.")
        return 1
    print(
        f"\n  Prices (per million tokens): {settings.llm_model} "
        f"${settings.llm_input_usd_per_million:.2f} in, "
        f"${settings.llm_output_usd_per_million:.2f} out. "
        "One answer is about $0.001."
    )
    print("  Live mode is ready. Use LLM=gemini on a command, e.g. make run LLM=gemini")
    return 0


if __name__ == "__main__":
    sys.exit(main())
