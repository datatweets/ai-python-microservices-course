"""Glue between the RAG chain and the API: build it per request, check it, shape the reply.

Given code. The endpoint (Lab 3.2) calls three functions in order:

    result  = invoke_chain(pipeline, request)        run the LCEL chain (errors -> 503)
    checked = apply_guardrails(result, pipeline)     Lab 3.3's checks, in a fixed order
    return    build_response(checked)                the camelCase DiagnosisResponse

Class 4 puts a Redis cache in front of this (app/services/cache.py), and its voice
pipeline calls the same `answer_question()` function, so keep these free of HTTP details.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Annotated, Any

import psycopg
from fastapi import Depends
from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable

from app.config import Settings, get_settings
from app.db.connection import get_db, hide_password
from app.errors import AppError, KnowledgeStoreUnavailableError, LlmUnavailableError
from app.logging import get_logger
from app.models.diagnosis import (
    Citation,
    DiagnosisAnswer,
    DiagnosisRequest,
    DiagnosisResponse,
    DiagnosisStatus,
    DiagnosisStep,
    Provider,
    Usage,
)
from app.rag import guardrails
from app.rag.pipeline import Evidence, build_rag_chain
from app.rag.retriever import KnowledgeRetriever
from app.services.embeddings import QueryEmbedder, get_query_embedder
from app.services.llm import get_llm, provider_of, usage_of
from app.services.recordings import RECORDING_MISS_WARNING
from app.services.retrieval import current_index_version

logger = get_logger(__name__)

DECLINE_SUMMARY = (
    "I don't have enough evidence in the manuals or the service history to answer this "
    "safely. Please escalate to second-line support."
)
LOCAL_MODES = ("local", "local-fallback")


@dataclass
class DiagnosisPipeline:
    """Everything one /diagnose request needs: the chain and the settings it runs with."""

    chain: Runnable[Any, dict[str, Any]]
    llm: BaseChatModel
    settings: Settings
    # Class 4: the cache embeds the question with the same embedder as the retriever,
    # and keys its entries by the index version (it changes when `make index` changes rows).
    embedder: QueryEmbedder | None = None
    source_version: Callable[[], int] | None = None


@dataclass
class CheckedAnswer:
    """The model's answer after every guardrail, plus what we learned on the way."""

    status: DiagnosisStatus
    answer: DiagnosisAnswer
    docs: list[Document]
    warnings: list[str] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    provider: Provider = "fake"


def get_diagnosis_pipeline(
    settings: Annotated[Settings, Depends(get_settings)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    embedder: Annotated[QueryEmbedder, Depends(get_query_embedder)],
    llm: Annotated[BaseChatModel, Depends(get_llm)],
) -> Iterator[DiagnosisPipeline]:
    """FastAPI dependency: a chain over this request's database connection."""
    retriever = KnowledgeRetriever(conn=conn, embedder=embedder, k=settings.rag_top_k)
    yield DiagnosisPipeline(
        chain=build_rag_chain(retriever, llm),
        llm=llm,
        settings=settings,
        embedder=embedder,
        source_version=lambda: current_index_version(conn),
    )


def invoke_chain(pipeline: DiagnosisPipeline, request: DiagnosisRequest) -> dict[str, Any]:
    """Run the chain. Database and model failures become clear 503 ProblemDetails."""
    try:
        return pipeline.chain.invoke(request)
    except (AppError, NotImplementedError):
        raise
    except psycopg.Error as exc:
        where = hide_password(pipeline.settings.database_url)
        raise KnowledgeStoreUnavailableError(
            f"The knowledge database at {where} failed during the search. Is it running? "
            "Try `make db-up`."
        ) from exc
    except Exception as exc:
        if pipeline.settings.llm_provider != "gemini":
            raise  # fake and recorded models never touch the network: this is a bug
        logger.warning(f"Gemini call failed: {type(exc).__name__}: {exc}")
        raise LlmUnavailableError(
            f"Gemini did not answer ({type(exc).__name__}). Try again, or use "
            "FIELDASSIST_LLM_PROVIDER=recorded."
        ) from exc


def abstain_threshold(docs: list[Document], settings: Settings) -> float:
    """Local vectors give lower similarities than Gemini vectors, so they get their own bar."""
    modes = {doc.metadata.get("embedding_mode") for doc in docs}
    if modes & set(LOCAL_MODES):
        return settings.abstain_local_score_threshold
    return settings.abstain_score_threshold


def apply_guardrails(result: dict[str, Any], pipeline: DiagnosisPipeline) -> CheckedAnswer:
    """Citations, unsupported claims, then abstain. Skipped guardrails leave a warning."""
    evidence: Evidence = result["evidence"]
    raw: AIMessage | None = result["llm_output"].get("raw")
    answer: DiagnosisAnswer | None = result["llm_output"].get("parsed")
    warnings = list(evidence.warnings)
    if raw is not None and raw.response_metadata.get("recording_miss"):
        warnings.append(RECORDING_MISS_WARNING)
    if answer is None:
        warnings.append("model-output-invalid: the model's reply did not match DiagnosisAnswer")
        answer = DiagnosisAnswer(summary="", steps=[], insufficient_evidence=True)
    embedding_modes = {doc.metadata.get("embedding_mode") for doc in result["docs"]}
    if "local-fallback" in embedding_modes:
        warnings.append("embedding: question not in the shipped query cache; used local vectors")

    retrieved_ids = {doc.metadata["chunk_id"] for doc in evidence.kept}
    no_warnings: list[str] = []  # typed, so mypy knows what call_guardrail returns
    answer, found = guardrails.call_guardrail(
        "enforce_citations",
        guardrails.enforce_citations,
        answer,
        retrieved_ids,
        default=(answer, no_warnings),
        warnings=warnings,
    )
    warnings += found
    answer, found = guardrails.call_guardrail(
        "check_unsupported_claims",
        guardrails.check_unsupported_claims,
        answer,
        evidence.kept,
        default=(answer, no_warnings),
        warnings=warnings,
    )
    warnings += found
    scores = [float(doc.metadata.get("score", 0.0)) for doc in evidence.kept]
    threshold = abstain_threshold(result["docs"], pipeline.settings)
    abstain = guardrails.call_guardrail(
        "should_abstain",
        guardrails.should_abstain,
        scores,
        answer,
        threshold,
        default=answer.insufficient_evidence,
        warnings=warnings,
    )
    return CheckedAnswer(
        status="insufficient_evidence" if abstain else "answered",
        answer=answer,
        docs=evidence.kept,
        warnings=warnings,
        usage=usage_of(raw, pipeline.settings),
        provider=provider_of(raw, pipeline.settings.llm_provider),
    )


def citations_for(steps: list[DiagnosisStep], docs: list[Document]) -> list[Citation]:
    """One Citation per distinct chunk the steps cite, in the order they are first cited."""
    by_id = {doc.metadata["chunk_id"]: doc.metadata for doc in docs}
    seen: list[str] = []
    for step in steps:
        seen += [c for c in step.citations if c in by_id and c not in seen]
    return [
        Citation(
            chunk_id=chunk_id,
            doc_id=by_id[chunk_id]["doc_id"],
            section=by_id[chunk_id]["section"],
            version=by_id[chunk_id].get("version"),
            source=by_id[chunk_id]["source"],
        )
        for chunk_id in seen
    ]


def build_response(checked: CheckedAnswer) -> DiagnosisResponse:
    """The API response: renumbered steps and their citations, or a polite decline."""
    if checked.status == "insufficient_evidence":
        summary, steps = DECLINE_SUMMARY, []
    else:
        summary = checked.answer.summary
        steps = [
            step.model_copy(update={"order": number})
            for number, step in enumerate(checked.answer.steps, start=1)
        ]
    return DiagnosisResponse(
        answer_id=str(uuid.uuid4()),
        status=checked.status,
        summary=summary,
        steps=steps,
        citations=citations_for(steps, checked.docs),
        warnings=checked.warnings,
        usage=checked.usage,
        provider=checked.provider,
    )


# ---- Outside HTTP: the eval, `make record` and Class 4's voice pipeline ----


def build_pipeline(
    conn: psycopg.Connection, settings: Settings, llm: BaseChatModel | None = None
) -> DiagnosisPipeline:
    """The same pipeline the endpoint gets, for code that has no FastAPI request."""
    llm = llm or get_llm(settings)
    embedder = get_query_embedder(settings, conn)
    retriever = KnowledgeRetriever(conn=conn, embedder=embedder, k=settings.rag_top_k)
    return DiagnosisPipeline(
        chain=build_rag_chain(retriever, llm),
        llm=llm,
        settings=settings,
        embedder=embedder,
        source_version=lambda: current_index_version(conn),
    )


def diagnose_with(
    conn: psycopg.Connection,
    settings: Settings,
    request: DiagnosisRequest,
    llm: BaseChatModel | None = None,
) -> DiagnosisResponse:
    """Run one request exactly like POST /api/v1/diagnose does on a cache miss."""
    from app.api.diagnose import answer_question  # a plain function, no HTTP

    return answer_question(request, build_pipeline(conn, settings, llm))
