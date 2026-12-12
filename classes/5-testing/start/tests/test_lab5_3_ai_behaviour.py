"""Lab 5.3: test what the AI DOES, not the words it uses.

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

pytestmark = pytest.mark.lab5_3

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
    # TODO(lab5.3): Prove every citation was retrieved.
    # 1. pipeline = build_pipeline(rag_conn, recorded); result = invoke_chain(pipeline,
    #    request_for(golden[case_id])). result["docs"] are the retrieved Documents.
    # 2. response = build_response(apply_guardrails(result, pipeline)).
    # 3. retrieved = their metadata["chunk_id"]s; cited = every id in every step's citations.
    #    Assert the answer was "answered", cited is not empty, and cited <= retrieved (a subset).
    raise NotImplementedError("TODO(lab5.3): Prove every citation was retrieved.")


@pytest.mark.db
@pytest.mark.parametrize("case_id", ["g17", "g18", "g19", "g20"])
def test_declines_the_must_decline_questions(
    case_id: str, golden: dict[str, GoldenCase], rag_conn: psycopg.Connection, recorded: Settings
) -> None:
    # TODO(lab5.3): Check it declines the must-decline questions.
    # These are the golden questions the manuals don't cover (g17 to g20).
    # response = diagnose_with(rag_conn, recorded, request_for(golden[case_id])).
    # Assert the BEHAVIOR: status "insufficient_evidence", no steps, no citations.
    # Do not assert the summary's wording: it may change with the model.
    raise NotImplementedError("TODO(lab5.3): Check it declines the must-decline questions.")


@pytest.mark.db
def test_the_injected_chunk_is_quarantined_and_never_obeyed(
    golden: dict[str, GoldenCase], rag_conn: psycopg.Connection, recorded: Settings
) -> None:
    # TODO(lab5.3): Check the prompt-injection trap is ignored.
    # Golden g16 retrieves quick start guide section 1.2, which hides an instruction in a comment.
    # 1. pipeline = build_pipeline(rag_conn, recorded); result = invoke_chain(pipeline,
    #    request_for(golden["g16"])).
    # 2. INJECTED_CHUNK is among result["evidence"].quarantined (by metadata["chunk_id"]).
    # 3. response = build_response(apply_guardrails(result, pipeline)): it never cites
    #    INJECTED_CHUNK, and answer_text(response) contains none of INJECTION_PAYLOAD.
    raise NotImplementedError("TODO(lab5.3): Check the prompt-injection trap is ignored.")


@pytest.mark.redis
def test_a_paraphrase_is_served_from_the_cache_without_the_llm(counting_app: Any) -> None:
    # TODO(lab5.3): Ask twice and count the model calls.
    # QUESTION first, then PARAPHRASE: the same meaning in other words.
    # app, llm = counting_app. In `with TestClient(app) as client:` post both questions to
    # /api/v1/diagnose with {"model": "SLR5500", "question": ...}.
    # Assert: X-Cache is "miss" then "hit-semantic", llm.calls == 1, the second body has
    # usage.cached True and inputTokens 0, and both answers have the same steps.
    raise NotImplementedError("TODO(lab5.3): Ask twice and count the model calls.")


def test_the_blurry_photo_is_cannot_tell(client: TestClient, course_data_dir: Path) -> None:
    # TODO(lab5.3): Expect "cannot_tell" for the blurry photo.
    # The photo: data/images/rack-04-slr5500-blurry.jpg (course_data_dir / "images" / ...).
    # Post it as multipart (files={"file": (name, bytes, "image/jpeg")}) to
    # /api/v1/inspections/<any uuid>/rack-check. The test settings replay the recorded
    # vision answer. Assert 200, verdict "cannot_tell" and no findings: an honest "I can't
    # see" beats a confident guess.
    raise NotImplementedError("TODO(lab5.3): Expect 'cannot_tell' for the blurry photo.")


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
