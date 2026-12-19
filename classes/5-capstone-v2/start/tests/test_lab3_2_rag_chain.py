"""Lab 3.2: query shaping, the Sources block, the LCEL RAG chain and POST /api/v1/diagnose.

Most tests use a static retriever (always the same two chunks) and the fake model, so
they need no database. Tests marked `db` run the real chain against the shipped index
in a Testcontainers pgvector (skipped without Docker).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.models.diagnosis import DiagnosisAnswer, DiagnosisRequest
from app.models.inspection import EquipmentModel
from app.rag.pipeline import build_rag_chain, format_context, shape_query
from app.rag.prompts import NO_SOURCES, parse_sources
from app.rag.retriever import RetrievalQuery
from app.services.fake_llm import FakeDiagnosisLLM
from app.services.rag import DiagnosisPipeline, diagnose_with, get_diagnosis_pipeline
from tests.fakes import StaticRetriever, fan_docs, make_doc

pytestmark = pytest.mark.lab3_2

DIAGNOSE = "/api/v1/diagnose"
FAN_QUESTION = "A fan module stopped after service. What should I check first?"
G01 = "I'm fitting a new fan module in the repeater. How do I know it is seated properly?"
G15 = "What is the receiver sensitivity of the SLR 5500?"


def request(**overrides: Any) -> DiagnosisRequest:
    """A valid DiagnosisRequest for the fan question."""
    body: dict[str, Any] = {"model": "SLR5500", "symptoms": [], "question": FAN_QUESTION}
    body.update(overrides)
    return DiagnosisRequest.model_validate(body)


@pytest.fixture
def diagnose_client(app: FastAPI, settings: Settings) -> Iterator[TestClient]:
    """The app with a pipeline over the two static chunks and the fake model."""
    fake_settings = settings.model_copy(update={"llm_provider": "fake"})
    llm = FakeDiagnosisLLM()
    pipeline = DiagnosisPipeline(
        chain=build_rag_chain(StaticRetriever.build(fan_docs()), llm),
        llm=llm,
        settings=fake_settings,
    )
    app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline
    with TestClient(app) as client:
        yield client


# ---- shape_query and format_context ----


def test_shape_query_embeds_the_question_and_searches_with_the_symptoms() -> None:
    query = shape_query(request(symptoms=["FAN_FAIL", "Tx power low"]))
    assert isinstance(query, RetrievalQuery)
    assert query.question == FAN_QUESTION, "Embed the question only (the query cache needs it)"
    assert query.keywords == f"{FAN_QUESTION} FAN_FAIL Tx power low", (
        "keywords = the question, then the symptoms, joined with spaces"
    )
    assert query.model == "SLR5500", "Pass the model on so the retriever can filter by it"


def test_shape_query_squeezes_spaces_and_skips_repeated_symptoms() -> None:
    query = shape_query(request(question="  Fan   stopped,  now what?  ", symptoms=["fan STOPPED"]))
    assert query.question == "Fan stopped, now what?", "Squeeze spaces: ' '.join(text.split())"
    assert query.keywords == "Fan stopped, now what?", (
        "Skip a symptom that is already in the question (compare lower-case)"
    )


def test_format_context_writes_numbered_source_blocks() -> None:
    docs = [make_doc("m#a#0", "  Refit the fan.  ", score=0.7149), make_doc("wo-1#w#0", "Fixed.")]
    docs[1].metadata.update(version=None, published=None, section="Work order SR-1", score=0.6)
    expected = (
        '<source n="1" id="m#a#0" doc="m" version="MN001437A01-AA" published="2015-03-01" '
        'section="11. SLR 5000 Series Maintenance > 11.6.1.6 Fan installation" score="0.71">\n'
        "Refit the fan.\n</source>\n\n"
        '<source n="2" id="wo-1#w#0" doc="wo-1" version="-" published="-" '
        'section="Work order SR-1" score="0.60">\nFixed.\n</source>'
    )
    assert format_context(docs).splitlines() == expected.splitlines(), (
        "Match the format in the TODO exactly: the recordings are keyed by the prompt text"
    )
    assert format_context(docs) == expected, "Same lines, but check the blank line between blocks"


def test_format_context_with_no_documents() -> None:
    assert format_context([]) == NO_SOURCES


def test_the_fake_model_can_read_your_sources_back() -> None:
    blocks = parse_sources(format_context(fan_docs()))
    assert [b.chunk_id for b in blocks] == [d.metadata["chunk_id"] for d in fan_docs()]
    assert blocks[0].score == pytest.approx(0.71)


# ---- The chain ----


def test_rag_chain_returns_a_cited_structured_answer() -> None:
    chain = build_rag_chain(StaticRetriever.build(fan_docs()), FakeDiagnosisLLM())
    result = chain.invoke(request())
    answer = result["llm_output"]["parsed"]
    assert isinstance(answer, DiagnosisAnswer), (
        "End with llm.with_structured_output(DiagnosisAnswer, include_raw=True)"
    )
    assert answer.steps and not answer.insufficient_evidence
    retrieved = {doc.metadata["chunk_id"] for doc in fan_docs()}
    assert all(set(step.citations) <= retrieved for step in answer.steps)


def test_rag_chain_keeps_every_intermediate_result() -> None:
    result = build_rag_chain(StaticRetriever.build(fan_docs()), FakeDiagnosisLLM()).invoke(
        request()
    )
    assert set(result) >= {"request", "query", "docs", "evidence", "llm_output"}, (
        "Use RunnablePassthrough.assign(...) so each step adds a key"
    )
    assert result["llm_output"]["raw"].usage_metadata["input_tokens"] > 0, "Keep include_raw=True"


def test_rag_chain_sends_the_shaped_query_to_the_retriever() -> None:
    retriever = StaticRetriever.build(fan_docs())
    build_rag_chain(retriever, FakeDiagnosisLLM()).invoke(request(symptoms=["FAN_FAIL"]))
    assert len(retriever.queries) == 1
    assert retriever.queries[0] == shape_query(request(symptoms=["FAN_FAIL"])), (
        "Feed itemgetter('query') into the retriever"
    )


def test_rag_chain_says_insufficient_evidence_without_sources() -> None:
    chain = build_rag_chain(StaticRetriever.build([]), FakeDiagnosisLLM())
    answer = chain.invoke(request())["llm_output"]["parsed"]
    assert answer.insufficient_evidence and not answer.steps


# ---- The endpoint ----


def test_diagnose_returns_cited_steps(diagnose_client: TestClient) -> None:
    response = diagnose_client.post(DIAGNOSE, json={"model": "SLR5500", "question": FAN_QUESTION})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "answered"
    assert body["provider"] == "fake"
    assert body["steps"][0]["order"] == 1 and body["steps"][0]["citations"]
    cited = {chunk for step in body["steps"] for chunk in step["citations"]}
    assert {c["chunkId"] for c in body["citations"]} == cited, (
        "Return rag.build_response(checked): it lists every cited chunk once"
    )
    assert body["citations"][0]["docId"] == "slr5500-bsim-aa"
    assert body["usage"]["inputTokens"] > 0 and body["usage"]["estCostUsd"] > 0


def test_diagnose_rejects_an_invalid_request(diagnose_client: TestClient) -> None:
    response = diagnose_client.post(DIAGNOSE, json={"model": "SLR8000", "question": "Hi"})
    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert fields == {"model", "question"}


def test_diagnose_turns_a_model_failure_into_503(app: FastAPI, settings: Settings) -> None:
    class BrokenChain:
        def invoke(self, _: Any) -> Any:
            raise TimeoutError("read timed out")

    gemini_settings = settings.model_copy(update={"llm_provider": "gemini"})
    pipeline = DiagnosisPipeline(
        chain=BrokenChain(),  # type: ignore[arg-type]  # a duck-typed stand-in chain
        llm=FakeDiagnosisLLM(),
        settings=gemini_settings,
    )
    app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline
    with TestClient(app) as client:
        response = client.post(DIAGNOSE, json={"model": "SLR5500", "question": FAN_QUESTION})
    assert response.status_code == 503, "Call rag.invoke_chain(pipeline, body): it maps errors"
    assert response.json()["type"].endswith("/upstream-unavailable")


# ---- Against the real index (Docker) ----


@pytest.mark.db
def test_real_index_fake_model_answers_from_fan_module_sources(
    rag_conn: psycopg.Connection, settings: Settings
) -> None:
    fake = settings.model_copy(update={"llm_provider": "fake"})
    response = diagnose_with(
        rag_conn, fake, DiagnosisRequest(model=EquipmentModel.SLR_5500, question=G01)
    )
    assert response.status == "answered"
    # The fake copies sentences from the top sources: fan-module repairs and the fan section.
    text = " ".join(step.action for step in response.steps).lower()
    assert "fan module" in text, response.steps


@pytest.mark.db
def test_real_index_recorded_gemini_answer_is_version_aware(
    rag_conn: psycopg.Connection, settings: Settings
) -> None:
    recorded = settings.model_copy(update={"llm_provider": "recorded"})
    response = diagnose_with(
        rag_conn, recorded, DiagnosisRequest(model=EquipmentModel.SLR_5500, question=G15)
    )
    assert response.provider == "recorded", (
        f"No recording matched, so the prompt differs from the shipped one: {response.warnings}"
    )
    assert response.status == "answered"
    assert "slr5500-datasheet-2023" in {c.doc_id for c in response.citations}
    assert "0.22" in " ".join(step.action for step in response.steps), "The 2023 value wins"
