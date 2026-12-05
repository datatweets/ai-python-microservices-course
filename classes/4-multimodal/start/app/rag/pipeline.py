"""The diagnostic RAG chain: shape the query, retrieve, screen, prompt, structured answer.

    DiagnosisRequest
      -> shape_query        question + symptoms + model -> RetrievalQuery      (Lab 3.2)
      -> retriever          hybrid search in pgvector   -> list[Document]      (given)
      -> screen_documents   quarantine injections, drop superseded versions    (given)
      -> format_context     numbered <source> blocks with chunk ids            (Lab 3.2)
      -> DIAGNOSIS_PROMPT | llm.with_structured_output(DiagnosisAnswer)        (Lab 3.2)

LCEL (LangChain Expression Language) joins steps with `|`, like a LINQ pipeline: each
step's output is the next step's input. `RunnablePassthrough.assign(x=...)` keeps the
input dict and adds one key, so at the end the result holds every intermediate value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from operator import itemgetter  # noqa: F401 (used in a TODO)
from typing import Any

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import (  # noqa: F401 (used in a TODO)
    Runnable,
    RunnableLambda,
    RunnablePassthrough,
)

from app.logging import get_logger
from app.models.diagnosis import DiagnosisAnswer, DiagnosisRequest  # noqa: F401
from app.rag import guardrails
from app.rag.prompts import DIAGNOSIS_PROMPT, NO_SOURCES  # noqa: F401 (used in a TODO)
from app.rag.retriever import RetrievalQuery

logger = get_logger(__name__)


# ---- Lab 3.2 ----


def shape_query(request: DiagnosisRequest) -> RetrievalQuery:
    """Turn a request into what the retriever searches with."""
    question = " ".join(request.question.split())
    extra = [s for s in request.symptoms if s.lower() not in question.lower()]
    keywords = " ".join([question, *extra])
    return RetrievalQuery(question=question, keywords=keywords, model=request.model)


def format_context(docs: list[Document]) -> str:
    """Number the chunks and wrap each in a <source> tag the model can cite."""
    if not docs:
        return NO_SOURCES
    blocks = []
    for number, doc in enumerate(docs, start=1):
        meta = doc.metadata
        header = (
            f'<source n="{number}" id="{meta["chunk_id"]}" doc="{meta["doc_id"]}" '
            f'version="{meta.get("version") or "-"}" section="{meta["section"]}" '
            f'score="{meta["score"]:.2f}">'
        )
        blocks.append(f"{header}\n{doc.page_content.strip()}\n</source>")
    return "\n\n".join(blocks)


def build_rag_chain(retriever: BaseRetriever, llm: BaseChatModel) -> Runnable[Any, dict[str, Any]]:
    """The whole RAG chain. Input: a DiagnosisRequest. Output: a dict with every step's result."""
    answer_llm = llm.with_structured_output(DiagnosisAnswer, include_raw=True)
    return (
        {"request": RunnablePassthrough(), "query": RunnableLambda(shape_query)}
        | RunnablePassthrough.assign(docs=itemgetter("query") | retriever)
        | RunnablePassthrough.assign(evidence=itemgetter("docs") | RunnableLambda(screen_documents))
        | RunnablePassthrough.assign(
            llm_output=RunnableLambda(prompt_inputs) | DIAGNOSIS_PROMPT | answer_llm
        )
    )


# ---- Given: screening and the prompt's inputs ----


@dataclass
class Evidence:
    """The retrieved chunks after screening: what the model may see, and what it may not."""

    kept: list[Document]
    quarantined: list[Document] = field(default_factory=list)
    superseded: list[Document] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def screen_documents(docs: list[Document]) -> Evidence:
    """Quarantine chunks with hidden instructions; drop sections a newer manual replaced."""
    evidence = Evidence(kept=[])
    for doc in docs:
        found: list[str] = guardrails.call_guardrail(
            "flag_injection",
            guardrails.flag_injection,
            doc.page_content,
            default=[],
            warnings=evidence.warnings,
        )
        if found:
            evidence.quarantined.append(doc)
            warning = f"quarantined: {doc.metadata['chunk_id']} looks like a prompt injection"
            evidence.warnings.append(warning)
            logger.warning(warning, extra={"fields": {"patterns": found}})
        else:
            evidence.kept.append(doc)
    drop_superseded(evidence)
    return evidence


def drop_superseded(evidence: Evidence) -> None:
    """If v3.1 of a manual says it supersedes v3.0, the same section from v3.0 goes."""
    newer = {
        (doc.metadata["supersedes"], doc.metadata["section"])
        for doc in evidence.kept
        if doc.metadata.get("supersedes")
    }
    for doc in list(evidence.kept):
        if (doc.metadata["doc_id"], doc.metadata["section"]) in newer:
            evidence.kept.remove(doc)
            evidence.superseded.append(doc)
            evidence.warnings.append(
                f"superseded: {doc.metadata['chunk_id']} (v{doc.metadata['version']}) "
                "was replaced by a newer manual version"
            )


def prompt_inputs(state: dict[str, Any]) -> dict[str, str]:
    """The values for DIAGNOSIS_PROMPT's {placeholders}."""
    request: DiagnosisRequest = state["request"]
    evidence: Evidence = state["evidence"]
    return {
        "model": request.model.value,
        "symptoms": "; ".join(request.symptoms) or "none given",
        "question": request.question,
        "context": format_context(evidence.kept),
    }
