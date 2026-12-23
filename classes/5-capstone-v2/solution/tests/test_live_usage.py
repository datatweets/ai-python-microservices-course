"""Given tests for live usage logging and the live settings (no lab marker, no network)."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import Settings
from app.services.usage import price_usd, record_live_call, reset_usage, spent_so_far


@pytest.fixture(autouse=True)
def fresh_total() -> Iterator[None]:
    """Every test starts at $0 and leaves nothing behind."""
    reset_usage()
    yield
    reset_usage()


def no_env(**overrides: Any) -> Settings:
    """Settings without the developer's .env file."""
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


def test_the_default_prices_are_the_published_ones() -> None:
    settings = no_env()
    assert (settings.llm_input_usd_per_million, settings.llm_output_usd_per_million) == (0.30, 2.50)
    assert (settings.tts_input_usd_per_million, settings.tts_output_usd_per_million) == (1.0, 12.0)


def test_a_diagnose_answer_costs_about_a_tenth_of_a_cent() -> None:
    # A live answer: 1,871 tokens in, 229 out.
    assert price_usd(no_env(), "llm", 1871, 229) == pytest.approx(0.0011338)


def test_ten_seconds_of_speech_costs_about_three_tenths_of_a_cent() -> None:
    # 25 audio tokens per second: 10 s is 250 output tokens, plus about 60 tokens of text in.
    assert price_usd(no_env(), "tts", 60, 250) == pytest.approx(0.00306)


def test_each_live_call_is_logged_and_added_up(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="app")
    record_live_call("chat", "gemini-3.5-flash-lite", 1871, 229, settings=no_env())
    record_live_call("chat", "gemini-3.5-flash-lite", 1871, 229, settings=no_env())
    assert spent_so_far() == (pytest.approx(0.0022676), 2)
    lines = [r for r in caplog.records if r.getMessage() == "live-call"]
    assert len(lines) == 2
    assert lines[-1].fields["spentUsd"] == pytest.approx(0.002268, abs=1e-6)  # type: ignore[attr-defined]


def test_live_vision_speech_and_tts_calls_are_logged() -> None:
    from app.services.multimodal import call_gemini

    usage = SimpleNamespace(prompt_token_count=1000, candidates_token_count=300,
                            thoughts_token_count=0)  # fmt: skip
    reply = SimpleNamespace(usage_metadata=usage)
    assert call_gemini("vision", lambda: reply, model="gemini-3.5-flash-lite") is reply
    assert spent_so_far() == (pytest.approx(0.00105), 1)


def test_live_chat_calls_are_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services.llm import GeminiChatModel

    message = AIMessage("{}", usage_metadata={"input_tokens": 1871, "output_tokens": 229,
                                              "total_tokens": 2100})  # fmt: skip
    result = ChatResult(generations=[ChatGeneration(message=message)])
    monkeypatch.setattr(ChatGoogleGenerativeAI, "_generate", lambda *args, **kwargs: result)
    model = GeminiChatModel(model="gemini-3.5-flash-lite", api_key="not-a-real-key")
    model.invoke("Is the fan seated?")
    assert spent_so_far() == (pytest.approx(0.0011338), 1)


def test_live_mode_embeds_new_questions_live() -> None:
    assert no_env().embedding_provider == "precomputed"
    assert no_env(llm_provider="gemini").embedding_provider == "gemini"
    chosen = no_env(llm_provider="gemini", embedding_provider="precomputed")
    assert chosen.embedding_provider == "precomputed", "a choice you make yourself is kept"
