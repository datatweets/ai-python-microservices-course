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
    # TODO(lab3.2): Build a RetrievalQuery from the request.
    # question = the request's question with runs of spaces squeezed (" ".join(text.split())).
    # keywords = the question, then each symptom that is not already in the question
    #            (compare lower-case), joined with spaces. Alarm codes in symptoms help
    #            full-text search; the question alone is what we embed (the query cache).
    # model = request.model (the retriever filters chunks by it).
    raise NotImplementedError("TODO(lab3.2): Build a RetrievalQuery from the request.")


def format_context(docs: list[Document]) -> str:
    """Number the chunks and wrap each in a <source> tag the model can cite."""
    # TODO(lab3.2): Format the documents as numbered source blocks.
    # Return NO_SOURCES if docs is empty. Otherwise one block per document, numbered from 1,
    # joined by a blank line ("\n\n"). Each block is three lines: the opening tag, the
    # document's page_content (stripped), then </source>. The opening tag is ONE line:
    #   <source n="N" id="CHUNK_ID" doc="DOC_ID" version="VERSION" section="SECTION" score="0.71">
    # The values are in doc.metadata ("chunk_id", "doc_id", "version", "section", "score").
    # VERSION is "-" when the version is None. The score has two decimals: f"{score:.2f}".
    raise NotImplementedError("TODO(lab3.2): Format the documents as numbered source blocks.")


def build_rag_chain(retriever: BaseRetriever, llm: BaseChatModel) -> Runnable[Any, dict[str, Any]]:
    """The whole RAG chain. Input: a DiagnosisRequest. Output: a dict with every step's result."""
    # TODO(lab3.2): Compose the chain with LCEL.
    # Four steps joined with |. Step 1 builds a dict from the request; each later step keeps
    # the dict and adds one key with RunnablePassthrough.assign(key=...):
    #   1. "request" = the input as it is, "query" = shape_query(input)
    #   2. add "docs":       the "query" value, sent through the retriever
    #   3. add "evidence":   screen_documents(the "docs" value)
    #   4. add "llm_output": prompt_inputs(the dict) -> DIAGNOSIS_PROMPT -> answer_llm, where
    #      answer_llm = llm.with_structured_output(DiagnosisAnswer, include_raw=True)
    # Tools, imported above: RunnablePassthrough(), RunnableLambda(fn), itemgetter("key").
    # llm_output is {"raw": AIMessage, "parsed": DiagnosisAnswer or None, "parsing_error": ...}.
    raise NotImplementedError("TODO(lab3.2): Compose the chain with LCEL.")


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
