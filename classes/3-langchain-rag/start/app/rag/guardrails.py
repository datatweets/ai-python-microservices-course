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
    # TODO(lab3.3): Keep only citations that point at retrieved chunks.
    # Per step: keep the citation ids that are in retrieved_ids, in order, without repeats.
    # Each id you drop adds a warning, and a step left with no citation is removed with a
    # warning of its own. The tests compare these texts exactly:
    #   f"citation-dropped: step {step.order} cited unknown chunk {chunk_id}"
    #   f"step-dropped: step {step.order} has no valid citation"
    # Return (the answer with only the kept steps, warnings). Pydantic objects are shared, so
    # don't change them in place: obj.model_copy(update={"field": value}) makes a copy.
    raise NotImplementedError("TODO(lab3.3): Keep only citations that point at retrieved chunks.")


def should_abstain(
    scores: Sequence[float], answer: DiagnosisAnswer, threshold: float = DEFAULT_ABSTAIN_THRESHOLD
) -> bool:
    """True when we must answer "insufficient evidence" instead of the model's steps."""
    # TODO(lab3.3): Decide whether to decline.
    # Decline (return True) if any of these is true:
    #   - no score reaches the threshold (careful: scores may be empty, and that declines),
    #   - the model itself set answer.insufficient_evidence,
    #   - the answer has no steps left (the other guardrails may have dropped them all).
    raise NotImplementedError("TODO(lab3.3): Decide whether to decline.")


def flag_injection(text: str) -> list[str]:
    """The INJECTION_PATTERNS found in this text (an empty list means it looks clean)."""
    # TODO(lab3.3): Return every injection pattern that matches the text.
    # Keep each pattern of INJECTION_PATTERNS for which matches(pattern, text) is True
    # (matches is given, above). The pipeline quarantines (and logs) any chunk with a match.
    raise NotImplementedError("TODO(lab3.3): Return every injection pattern that matches the text.")


def check_unsupported_claims(
    answer: DiagnosisAnswer, docs: Sequence[Document], min_overlap: float = MIN_CLAIM_OVERLAP
) -> tuple[DiagnosisAnswer, list[str]]:
    """Drop steps whose words mostly do not appear in the chunks they cite."""
    # TODO(lab3.3): Check each step against the text it cites.
    # A step's overlap is the share of its distinct words (tokenize(step.action)) that also
    # appear in the text of the chunks it cites. Find a chunk's text through its
    # metadata["chunk_id"] in docs. A step with no words has an overlap of 0.0.
    # Keep the step if overlap >= min_overlap. Otherwise drop it with this warning (one
    # f-string, split in two here):
    #   f"unsupported-claim: step {step.order} shares only {overlap:.0%} "
    #   "of its words with its sources"
    # Return (the answer with only the kept steps, warnings).
    raise NotImplementedError("TODO(lab3.3): Check each step against the text it cites.")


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
