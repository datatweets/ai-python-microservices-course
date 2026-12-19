"""Live usage: every live Gemini call is priced and logged. Given.

Recorded and fake answers cost nothing and never come here. After a live call:

    record_live_call("chat", model, 1871, 229)

writes one log line with what the call cost and how much this process has spent so far:

    {"msg": "live-call", "what": "chat", "model": "gemini-3.5-flash-lite",
     "inputTokens": 1871, "outputTokens": 229, "costUsd": 0.001134, "spentUsd": 0.0123, ...}

The total counts one running process (the API, or one script); it starts again at $0 when
the process restarts. Query embeddings (about $0.000003 a question) are not counted.
"""

from __future__ import annotations

import threading
from typing import Literal

from app.config import Settings
from app.logging import get_logger

logger = get_logger(__name__)

# What kind of call it was decides its price (dollars per million tokens, from settings).
PriceKind = Literal["llm", "tts"]

_lock = threading.Lock()
_spent = {"usd": 0.0, "calls": 0}


def prices(settings: Settings, kind: PriceKind) -> tuple[float, float]:
    """(input, output) dollars per million tokens for this kind of call."""
    if kind == "tts":
        return settings.tts_input_usd_per_million, settings.tts_output_usd_per_million
    return settings.llm_input_usd_per_million, settings.llm_output_usd_per_million


def price_usd(settings: Settings, kind: PriceKind, input_tokens: int, output_tokens: int) -> float:
    """Dollars for this many tokens."""
    input_price, output_price = prices(settings, kind)
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def record_live_call(
    what: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    kind: PriceKind = "llm",
    settings: Settings | None = None,
) -> float:
    """Price one live call, add it to this process's total, log one line. Returns the price."""
    if settings is None:
        from app.config import get_settings

        settings = get_settings()
    cost = price_usd(settings, kind, input_tokens, output_tokens)
    with _lock:
        _spent["usd"] += cost
        _spent["calls"] += 1
        spent = _spent["usd"]
    logger.info(
        "live-call",
        extra={
            "fields": {
                "what": what,
                "model": model,
                "inputTokens": input_tokens,
                "outputTokens": output_tokens,
                "costUsd": round(cost, 6),
                "spentUsd": round(spent, 6),
            }
        },
    )
    return cost


def spent_so_far() -> tuple[float, int]:
    """(dollars, calls) spent on live calls by this process."""
    with _lock:
        return _spent["usd"], int(_spent["calls"])


def reset_usage() -> None:
    """Start again at $0 (tests use this)."""
    with _lock:
        _spent["usd"], _spent["calls"] = 0.0, 0
