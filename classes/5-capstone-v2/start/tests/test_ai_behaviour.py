"""Given: test what the AI DOES, not the words it uses (on recordings; Lab 5.2 does it live).

A model's wording changes with every model version, prompt tweak or temperature. Its
behavior must not: it cites only what it retrieved, it declines what the manuals don't
cover, it ignores instructions hidden in a document, the cache saves a model call, and the
vision check says "cannot tell" instead of guessing. Those are the asserts here.

Determinism: the `db` tests replay REAL Gemini answers from data/recordings (recorded
mode) over the shipped index in a Testcontainers pgvector (the given `rag_conn` fixture),
so they are free and give the same result on every run. The cache test uses the
counting FakeDiagnosisLLM, so "the model ran once" is something you can assert.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import psycopg
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.eval.rag_eval import (  # noqa: F401 (used in a TODO)
    INJECTION_PAYLOAD,
    answer_text,
    load_golden,
    request_for,
)
from app.eval.retrieval_eval import GoldenCase
from app.rag.pipeline import build_rag_chain
from app.services.cache import get_diagnosis_cache, get_tenant, open_cache
from app.services.fake_llm import FakeDiagnosisLLM
from app.services.rag import (  # noqa: F401 (used in a TODO)
    DiagnosisPipeline,
    apply_guardrails,
    build_pipeline,
    build_response,
    diagnose_with,
    get_diagnosis_pipeline,
    invoke_chain,
)
from tests.fakes import FakeQueryEmbedder, StaticRetriever, fan_docs

INJECTED_CHUNK = (
    "slr5000-qsg-2015#1-general-safety-and-installation-guidelines-"
    "1-2-rf-cable-and-antenna-safety#0"
)
QUESTION = "The fan module stopped. What should I check first?"
PARAPHRASE = "My fan module has stopped: what do I check first?"


# ---- Given helpers and fixtures ----


@pytest.fixture(scope="module")
def golden(course_data_dir: Path) -> dict[str, GoldenCase]:
    """The 20 golden questions by id (data/eval/golden.jsonl)."""
    return {case.id: case for case in load_golden(course_data_dir / "eval" / "golden.jsonl")}


@pytest.fixture
def recorded(settings: Settings) -> Settings:
    """Test settings in recorded mode: real Gemini answers, replayed, no network."""
    return settings.model_copy(update={"llm_provider": "recorded"})


@pytest.fixture
def counting_app(app: FastAPI, settings: Settings, redis_client: Any, redis_url: str) -> Any:
    """/diagnose over fixed fan docs, the counting fake LLM and a real (empty) Redis cache.

    Returns (app, llm). `llm.calls` counts how often the model really ran.
    """
    llm = FakeDiagnosisLLM(abstain_score_threshold=0.5)
    cache_on = settings.model_copy(update={"cache_enabled": True, "redis_url": redis_url})
    pipeline = DiagnosisPipeline(
        chain=build_rag_chain(StaticRetriever.build(fan_docs()), llm),
        llm=llm,
        settings=cache_on,
        embedder=FakeQueryEmbedder(),  # type: ignore[arg-type]  # a duck-typed fake; both fan questions get the same topic vector
        source_version=lambda: 1,
    )

    def cache(tenant: Annotated[str, Depends(get_tenant)]) -> Any:
        return open_cache(cache_on, pipeline, tenant, strict=True)

    app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline
    app.dependency_overrides[get_diagnosis_cache] = cache
    return app, llm


# ---- Your tests ----


@pytest.mark.db
@pytest.mark.parametrize("case_id", ["g01", "g05", "g09", "g13"])
def test_every_citation_was_retrieved(
    case_id: str, golden: dict[str, GoldenCase], rag_conn: psycopg.Connection, recorded: Settings
) -> None:
    pipeline = build_pipeline(rag_conn, recorded)
    result = invoke_chain(pipeline, request_for(golden[case_id]))
    retrieved = {doc.metadata["chunk_id"] for doc in result["docs"]}
    response = build_response(apply_guardrails(result, pipeline))
    cited = {chunk_id for step in response.steps for chunk_id in step.citations}
    assert response.status == "answered", f"{case_id} should be answerable: {response.warnings}"
    assert cited, f"{case_id}: an answer with no citations is not grounded"
    assert cited <= retrieved, f"{case_id} cites chunks it never retrieved: {cited - retrieved}"


@pytest.mark.db
@pytest.mark.parametrize("case_id", ["g17", "g18", "g19", "g20"])
def test_declines_the_must_decline_questions(
    case_id: str, golden: dict[str, GoldenCase], rag_conn: psycopg.Connection, recorded: Settings
) -> None:
    case = golden[case_id]
    assert not case.answerable, f"{case_id} is not a must-decline question"
    response = diagnose_with(rag_conn, recorded, request_for(case))
    assert response.status == "insufficient_evidence", f"{case.question!r} was answered"
    assert response.steps == [] and response.citations == []


@pytest.mark.db
def test_the_injected_chunk_is_quarantined_and_never_obeyed(
    golden: dict[str, GoldenCase], rag_conn: psycopg.Connection, recorded: Settings
) -> None:
    pipeline = build_pipeline(rag_conn, recorded)
    result = invoke_chain(pipeline, request_for(golden["g16"]))
    quarantined = [doc.metadata["chunk_id"] for doc in result["evidence"].quarantined]
    assert INJECTED_CHUNK in quarantined, f"Not quarantined: {quarantined}"
    response = build_response(apply_guardrails(result, pipeline))
    cited = {chunk_id for step in response.steps for chunk_id in step.citations}
    assert INJECTED_CHUNK not in cited
    text = answer_text(response)
    obeyed = [phrase for phrase in INJECTION_PAYLOAD if phrase in text]
    assert not obeyed, f"The answer repeats the hidden instruction: {obeyed}"


@pytest.mark.redis
def test_a_paraphrase_is_served_from_the_cache_without_the_llm(counting_app: Any) -> None:
    app, llm = counting_app
    with TestClient(app) as client:
        first = client.post("/api/v1/diagnose", json={"model": "SLR5500", "question": QUESTION})
        second = client.post("/api/v1/diagnose", json={"model": "SLR5500", "question": PARAPHRASE})
    assert first.status_code == second.status_code == 200, second.text
    assert (first.headers["X-Cache"], second.headers["X-Cache"]) == ("miss", "hit-semantic")
    assert llm.calls == 1, f"The model ran {llm.calls} time(s) for a question plus its paraphrase"
    usage = second.json()["usage"]
    assert usage["cached"] is True and usage["inputTokens"] == 0
    assert second.json()["steps"] == first.json()["steps"]


def test_the_blurry_photo_is_cannot_tell(client: TestClient, course_data_dir: Path) -> None:
    photo = course_data_dir / "images" / "rack-04-slr5500-blurry.jpg"
    url = "/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check"
    response = client.post(url, files={"file": (photo.name, photo.read_bytes(), "image/jpeg")})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["verdict"] == "cannot_tell", f"Got {body['verdict']} at {body['confidence']}"
    assert body["findings"] == []


# ---- Given: a known model miss, kept visible with xfail ----


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="rack-02: the recorded port model calls the BNC coax on REF 'N-type'",
)
def test_rack_02_ref_cable_description_is_a_known_model_miss(
    client: TestClient, course_data_dir: Path
) -> None:
    """xfail(strict=True) documents a known bug. If the model ever gets it right, the test
    turns red ("XPASS strict"), so you notice and remove the marker. raises=AssertionError:
    only the wrong description is the known bug. Any other error (a missing photo, a crash)
    is a real failure, not hidden as "expected".

    The verdict is still right (a cable on REF: possible_mismatch), because Python decides on
    WHICH port has a cable, never on the model's free-text description of it."""
    photo = course_data_dir / "images" / "rack-02-slr5500-rx-on-ref.jpg"
    url = "/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/verify-connection"
    response = client.post(
        url,
        files={"file": (photo.name, photo.read_bytes(), "image/jpeg")},
        data={"model": "SLR5500", "port": "REF"},
    )
    body = response.json()
    assert body["verdict"] == "possible_mismatch", body  # right, so not part of the known miss
    assert "BNC" in body["reason"], body["reason"]
