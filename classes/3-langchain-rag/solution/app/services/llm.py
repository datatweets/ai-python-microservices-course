"""The LLM factory: one chat model for the whole app, in fake, recorded or gemini mode. Given.

Every mode returns a LangChain `BaseChatModel`, so the chains never change:

    fake      FakeDiagnosisLLM: deterministic and extractive, no network (tests use it)
    recorded  RecordedChatModel: replays real Gemini answers from data/recordings/rag
              (the default: real answers, zero cost); a miss falls back to the fake
    gemini    GeminiChatModel: live calls with a timeout, max_output_tokens and 1 retry

Cost rules (ARCHITECTURE §9): every live call has a client timeout and a
`max_output_tokens` cap, and the SDK's own retries are off (one attempt). We retry once
ourselves, visibly, so a slow or rate-limited API can't hang the class for minutes.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from operator import itemgetter
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends
from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.outputs import ChatResult
from langchain_core.runnables import Runnable, RunnablePassthrough
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.errors import LlmUnavailableError
from app.logging import get_logger
from app.models.diagnosis import Provider, Usage
from app.paths import find_data_dir

logger = get_logger(__name__)

# Gemini 3 models "think" before answering, and thinking tokens count against
# max_output_tokens. "minimal" keeps the budget for the JSON answer itself.
THINKING_LEVEL = "minimal"
RETRY_WAIT_SECONDS = 2.0  # our one visible retry (429 rate limit or 5xx)
CHARS_PER_TOKEN = 4  # rough rule of thumb, used only to estimate the fake model's usage


# ---- Shared helpers (all three modes use them) ----


def render_messages(messages: Sequence[BaseMessage]) -> str:
    """The prompt as one stable string: each message's role, then its text."""
    return "\n\n".join(f"[{message.type}]\n{message.text}" for message in messages)


def estimate_tokens(text: str) -> int:
    """About 4 characters per token. Real token counts come from the API's usage data."""
    return max(1, len(text) // CHARS_PER_TOKEN)


def usage_of(message: AIMessage | None, settings: Settings) -> Usage:
    """Tokens from a model reply's `usage_metadata`, and their price on live Gemini."""
    meta: Mapping[str, Any] = (message.usage_metadata if message is not None else None) or {}
    input_tokens = int(meta.get("input_tokens", 0))
    output_tokens = int(meta.get("output_tokens", 0))
    return Usage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        est_cost_usd=round(cost_usd(input_tokens, output_tokens, settings), 8),
    )


def cost_usd(input_tokens: int, output_tokens: int, settings: Settings) -> float:
    """Dollars for this many tokens at the configured per-million prices."""
    return (
        input_tokens * settings.llm_input_usd_per_million
        + output_tokens * settings.llm_output_usd_per_million
    ) / 1_000_000


def json_schema_structured_output(
    model: BaseChatModel, schema: type[BaseModel], *, include_raw: bool = False
) -> Runnable[LanguageModelInput, Any]:
    """`with_structured_output` the way ChatGoogleGenerativeAI does it (method="json_schema").

    Bind the schema as `response_json_schema`, then parse the reply's JSON text into the
    Pydantic model. With include_raw=True you get {"raw", "parsed", "parsing_error"}.
    The fake and recorded models use this, so every mode behaves the same.
    """
    bound = model.bind(
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
    )
    parser = PydanticOutputParser(pydantic_object=schema)
    if not include_raw:
        return bound | parser
    parse_or_none = RunnablePassthrough.assign(
        parsed=itemgetter("raw") | parser, parsing_error=lambda _: None
    ).with_fallbacks(
        [RunnablePassthrough.assign(parsed=lambda _: None)], exception_key="parsing_error"
    )
    return {"raw": bound} | parse_or_none


def provider_of(message: AIMessage | None, default: Provider) -> Provider:
    """Who really answered: fake and recorded replies say so in their response_metadata."""
    if message is None:
        return default
    return message.response_metadata.get("provider", default)


# ---- Live Gemini ----


class GeminiChatModel(ChatGoogleGenerativeAI):
    """ChatGoogleGenerativeAI with exactly one visible retry on 429 and 5xx errors.

    Every call is also priced and logged (app/services/usage.py).
    """

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Call Gemini; on a rate limit or server error wait a moment and try once more."""
        from langchain_google_genai.chat_models import GoogleAPIError, GoogleRateLimitError

        from app.services.usage import record_live_call

        try:
            result = super()._generate(messages, stop, run_manager, **kwargs)
        except (GoogleRateLimitError, GoogleAPIError) as exc:
            logger.warning(f"Gemini call failed ({type(exc).__name__}); retrying once")
            time.sleep(RETRY_WAIT_SECONDS)
            result = super()._generate(messages, stop, run_manager, **kwargs)
        message = result.generations[0].message if result.generations else None
        meta = (message.usage_metadata if isinstance(message, AIMessage) else None) or {}
        record_live_call(
            "chat", self.model, int(meta.get("input_tokens", 0)), int(meta.get("output_tokens", 0))
        )
        return result


def build_gemini_chat(settings: Settings) -> GeminiChatModel:
    """The live chat model: AI Studio key or Vertex AI, timeout, token cap, no SDK retries."""
    from app.tls import ssl_context

    common: dict[str, Any] = {
        "model": settings.llm_model,
        "max_output_tokens": settings.llm_max_output_tokens,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": 1,  # 1 = one attempt, no silent SDK retries (0 would mean "default")
        "thinking_level": THINKING_LEVEL,
        "client_args": {"verify": ssl_context(settings)},
    }
    if settings.google_use_vertex:
        if not settings.google_cloud_project:
            raise LlmUnavailableError(
                "FIELDASSIST_GOOGLE_USE_VERTEX=true needs FIELDASSIST_GOOGLE_CLOUD_PROJECT."
            )
        return GeminiChatModel(
            vertexai=True,
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
            **common,
        )
    if settings.google_api_key is None:
        raise LlmUnavailableError(
            "No Gemini key: set FIELDASSIST_GOOGLE_API_KEY in .env, or use "
            "FIELDASSIST_LLM_PROVIDER=recorded (no key needed)."
        )
    return GeminiChatModel(api_key=settings.google_api_key, **common)


# ---- The factory ----


def recordings_dir(settings: Settings) -> Path:
    """data/recordings/rag (or FIELDASSIST_RECORDINGS_DIR)."""
    if settings.recordings_dir:
        return Path(settings.recordings_dir).expanduser().resolve()
    return find_data_dir(settings) / "recordings" / "rag"


def build_fake_llm(settings: Settings) -> BaseChatModel:
    """The fake model. It can't tell which vectors made the scores, so it uses the lower bar;
    the abstain guardrail then applies the exact threshold for the embedding mode."""
    from app.services.fake_llm import FakeDiagnosisLLM

    threshold = min(settings.abstain_score_threshold, settings.abstain_local_score_threshold)
    return FakeDiagnosisLLM(abstain_score_threshold=threshold)


def build_llm(settings: Settings) -> BaseChatModel:
    """The chat model for `llm_provider`: fake, recorded (default) or gemini."""
    if settings.llm_provider == "fake":
        return build_fake_llm(settings)
    if settings.llm_provider == "gemini":
        return build_gemini_chat(settings)
    from app.services.recordings import RecordedChatModel

    return RecordedChatModel(
        model_name=settings.llm_model,
        recordings_dir=recordings_dir(settings),
        fallback=build_fake_llm(settings),
    )


_llms: dict[tuple[Any, ...], BaseChatModel] = {}


def get_llm(settings: Annotated[Settings, Depends(get_settings)]) -> BaseChatModel:
    """FastAPI dependency: one chat model per configuration, built on first use."""
    key = (
        settings.llm_provider,
        settings.llm_model,
        settings.data_dir,
        settings.recordings_dir,
        settings.abstain_score_threshold,
        settings.abstain_local_score_threshold,
    )
    if key not in _llms:
        _llms[key] = build_llm(settings)
    return _llms[key]
