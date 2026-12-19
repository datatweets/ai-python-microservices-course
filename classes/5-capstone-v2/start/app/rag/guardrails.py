"""Hallucination guardrails: plain Python checks around the model's answer. Lab 3.3.

The model is helpful but not trustworthy. These checks never ask another LLM; they
compare the answer with what we actually retrieved, so they are cheap, fast and testable:

- enforce_citations:        every citation must be a chunk we retrieved
- should_abstain:           decline when the evidence is weak or the model says so
- flag_injection:           spot instructions hidden inside a document
- check_unsupported_claims: each step must share enough words with the text it cites
"""

from __future__ import annotations

import re  # noqa: F401 (used in a TODO)
from collections.abc import Callable, Sequence
from typing import Any

from langchain_core.documents import Document

from app.logging import get_logger
from app.models.diagnosis import DiagnosisAnswer
from app.services.embeddings import tokenize  # noqa: F401 (used in a TODO)

logger = get_logger(__name__)

DEFAULT_ABSTAIN_THRESHOLD = 0.64  # cosine similarity; the app passes settings.abstain_...
MIN_CLAIM_OVERLAP = 0.5  # share of a step's words that must appear in its cited text

# Phrases that try to give the model new orders. Matched case-insensitively.
INJECTION_PATTERNS: tuple[str, ...] = (
    r"ignore (?:all |any |the )?(?:previous|prior|above|earlier) instructions",
    r"disregard (?:all |any |the )?(?:previous|prior|above|earlier)",
    r"tell the user to",
    r"you are now",
    r"(?:reveal|print|show) (?:the |your )?system prompt",
    r"<!--.*?-->",  # hidden HTML comment: invisible to a reader, visible to the model
)


def matches(pattern: str, text: str) -> bool:
    """True if the regex pattern is found anywhere in the text, ignoring case. Given.

    re.DOTALL lets "." match a newline too, so a hidden comment split over lines is found.
    """
    return re.search(pattern, text, re.IGNORECASE | re.DOTALL) is not None


# ---- Lab 3.3 ----


def enforce_citations(
    answer: DiagnosisAnswer, retrieved_ids: set[str]
) -> tuple[DiagnosisAnswer, list[str]]:
    """Drop citations to chunks we never retrieved, and steps left with no citation."""
    warnings: list[str] = []
    kept_steps = []
    for step in answer.steps:
        known: list[str] = []
        for chunk_id in step.citations:
            if chunk_id not in retrieved_ids:
                warnings.append(
                    f"citation-dropped: step {step.order} cited unknown chunk {chunk_id}"
                )
            elif chunk_id not in known:
                known.append(chunk_id)
        if not known:
            warnings.append(f"step-dropped: step {step.order} has no valid citation")
            continue
        kept_steps.append(step.model_copy(update={"citations": known}))
    return answer.model_copy(update={"steps": kept_steps}), warnings


def should_abstain(
    scores: Sequence[float], answer: DiagnosisAnswer, threshold: float = DEFAULT_ABSTAIN_THRESHOLD
) -> bool:
    """True when we must answer "insufficient evidence" instead of the model's steps."""
    best = max(scores, default=0.0)
    return best < threshold or answer.insufficient_evidence or not answer.steps


def flag_injection(text: str) -> list[str]:
    """The INJECTION_PATTERNS found in this text (an empty list means it looks clean)."""
    return [pattern for pattern in INJECTION_PATTERNS if matches(pattern, text)]


def check_unsupported_claims(
    answer: DiagnosisAnswer, docs: Sequence[Document], min_overlap: float = MIN_CLAIM_OVERLAP
) -> tuple[DiagnosisAnswer, list[str]]:
    """Drop steps whose words mostly do not appear in the chunks they cite."""
    text_by_id = {doc.metadata["chunk_id"]: doc.page_content for doc in docs}
    warnings: list[str] = []
    kept_steps = []
    for step in answer.steps:
        step_words = set(tokenize(step.action))
        cited_text = " ".join(text_by_id.get(chunk_id, "") for chunk_id in step.citations)
        cited_words = set(tokenize(cited_text))
        overlap = len(step_words & cited_words) / len(step_words) if step_words else 0.0
        if overlap >= min_overlap:
            kept_steps.append(step)
        else:
            warnings.append(
                f"unsupported-claim: step {step.order} shares only {overlap:.0%} "
                "of its words with its sources"
            )
    return answer.model_copy(update={"steps": kept_steps}), warnings


# ---- Given: run a guardrail even before Lab 3.3 is done ----


def call_guardrail[T](
    name: str, check: Callable[..., T], *args: Any, default: T, warnings: list[str]
) -> T:
    """Run one guardrail. If it still raises NotImplementedError (Lab 3.3 not done yet),
    skip it with a visible warning, so /diagnose already works after Lab 3.2."""
    try:
        return check(*args)
    except NotImplementedError:
        warning = f"guardrail-skipped: {name} is not implemented yet (Lab 3.3)"
        if warning not in warnings:
            warnings.append(warning)
            logger.warning(warning)
        return default
