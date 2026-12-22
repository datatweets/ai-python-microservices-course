"""Given code for Day 3: the LLM factory, the fake model and the recorder (no lab marker).

These pass before you start: they show how fake, recorded and gemini modes behave.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.config import Settings
from app.errors import LlmUnavailableError
from app.models.diagnosis import DiagnosisAnswer
from app.services.fake_llm import FakeDiagnosisLLM
from app.services.llm import GeminiChatModel, build_gemini_chat, build_llm, usage_of
from app.services.recordings import RecordedChatModel, recording_key, save_recording
from tests.fakes import fan_docs, sources_block

QUESTION = "Question: The fan stopped. What should I check first?"


def diagnosis_prompt(docs: list) -> list:  # type: ignore[type-arg]
    """A minimal diagnosis prompt with a Sources block."""
    return [
        SystemMessage(content="Answer from the sources."),
        HumanMessage(
            content=f"Equipment model: SLR5500\n{QUESTION}\n\nSources:\n{sources_block(docs)}"
        ),
    ]


def test_fake_model_is_deterministic_and_cites_what_it_read() -> None:
    structured = FakeDiagnosisLLM().with_structured_output(DiagnosisAnswer)
    first = structured.invoke(diagnosis_prompt(fan_docs()))
    assert first == structured.invoke(diagnosis_prompt(fan_docs()))
    assert isinstance(first, DiagnosisAnswer) and first.steps
    assert {c for step in first.steps for c in step.citations} <= {
        doc.metadata["chunk_id"] for doc in fan_docs()
    }


def test_fake_model_abstains_when_no_source_passes_its_threshold() -> None:
    weak = [
        doc.model_copy(update={"metadata": {**doc.metadata, "score": 0.1}}) for doc in fan_docs()
    ]
    answer = (
        FakeDiagnosisLLM(abstain_score_threshold=0.5)
        .with_structured_output(DiagnosisAnswer)
        .invoke(diagnosis_prompt(weak))
    )
    assert answer.insufficient_evidence and answer.steps == []


def test_fake_model_reports_estimated_tokens(settings: Settings) -> None:
    raw = FakeDiagnosisLLM().invoke(diagnosis_prompt(fan_docs()))
    usage = usage_of(raw, settings)
    assert usage.input_tokens > 50 and usage.output_tokens > 0 and usage.est_cost_usd > 0


def test_recording_key_depends_on_model_and_prompt() -> None:
    prompt = diagnosis_prompt(fan_docs())
    assert recording_key("gemini-3.5-flash-lite", prompt) == recording_key(
        "gemini-3.5-flash-lite", prompt
    )
    assert recording_key("other-model", prompt) != recording_key("gemini-3.5-flash-lite", prompt)
    assert recording_key("gemini-3.5-flash-lite", prompt[:1]) != recording_key(
        "gemini-3.5-flash-lite", prompt
    )


def test_recorded_model_replays_and_falls_back_to_the_fake(tmp_path: Path) -> None:
    prompt = diagnosis_prompt(fan_docs())
    reply = {"summary": "Refit the fan module.", "steps": [], "insufficientEvidence": True}
    message = AIMessage(
        content=json.dumps(reply),
        usage_metadata={"input_tokens": 900, "output_tokens": 40, "total_tokens": 940},
    )
    save_recording(tmp_path, recording_key("m", prompt), "m", "prompt", message, "t1")
    model = RecordedChatModel(model_name="m", recordings_dir=tmp_path, fallback=FakeDiagnosisLLM())
    hit = model.with_structured_output(DiagnosisAnswer, include_raw=True).invoke(prompt)
    assert hit["parsed"].summary == "Refit the fan module."
    assert hit["raw"].response_metadata["provider"] == "recorded"
    assert hit["raw"].usage_metadata["input_tokens"] == 900
    miss = model.invoke(prompt[:1] + [HumanMessage(content="something else")])
    assert miss.response_metadata["recording_miss"] is True
    assert miss.response_metadata["provider"] == "fake"


def test_factory_builds_each_mode(settings: Settings) -> None:
    assert isinstance(
        build_llm(settings.model_copy(update={"llm_provider": "fake"})), FakeDiagnosisLLM
    )
    assert isinstance(build_llm(settings), RecordedChatModel), "recorded is the default"


def test_gemini_mode_follows_the_cost_rules(settings: Settings) -> None:
    keyed = settings.model_copy(update={"llm_provider": "gemini", "google_api_key": "test-key"})
    model = build_gemini_chat(keyed)
    assert isinstance(model, GeminiChatModel)
    assert model.max_retries == 1, "One attempt: no silent SDK retries"
    assert model.timeout == 20.0 and model.max_output_tokens == 1024
    assert model.model == "gemini-3.5-flash-lite"


def test_gemini_mode_without_a_key_is_a_clear_error(settings: Settings) -> None:
    with pytest.raises(LlmUnavailableError, match="FIELDASSIST_GOOGLE_API_KEY"):
        build_gemini_chat(
            settings.model_copy(update={"llm_provider": "gemini", "google_api_key": None})
        )
