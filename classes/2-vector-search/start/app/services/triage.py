"""Pure business rules for intake: priority, inspection ids and the work-order summary.

These are plain functions with no FastAPI in sight, so they're easy to unit test.
"""

from __future__ import annotations

import uuid

from app.models.inspection import InspectionRequest, Priority, Severity

# A fixed namespace makes uuid5 deterministic: the same idempotency key always gives
# the same inspection id, on every machine and after every restart.
INSPECTION_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://fielddx.example/inspections")

# Words that mean "possible fire": bump the priority one level.
DANGER_WORDS = ("smoke", "burning", "sparking")

BASE_PRIORITY = {
    Severity.CRITICAL: Priority.P1,
    Severity.HIGH: Priority.P2,
    Severity.MEDIUM: Priority.P3,
    Severity.LOW: Priority.P4,
}

# Most urgent first, so "one level up" means "one step left in this list".
PRIORITY_ORDER = [Priority.P1, Priority.P2, Priority.P3, Priority.P4]

MAX_SUMMARY_CHARS = 200


def compute_priority(severity: Severity, symptoms: list[str]) -> Priority:
    """Turn severity + symptoms into a P1-P4 priority."""
    priority = BASE_PRIORITY[severity]
    mentions_danger = any(word in symptom.lower() for symptom in symptoms for word in DANGER_WORDS)
    if mentions_danger:
        index = PRIORITY_ORDER.index(priority)
        priority = PRIORITY_ORDER[max(index - 1, 0)]
    return priority


def make_inspection_id(idempotency_key: str | None) -> uuid.UUID:
    """Return a stable id for a retried request, or a fresh random id."""
    if idempotency_key:
        return uuid.uuid5(INSPECTION_ID_NAMESPACE, idempotency_key)
    return uuid.uuid4()


def build_summary(request: InspectionRequest) -> str:
    """One short line for the work order, e.g. "RX-200 NW-7Q2K9P4M: PA fan alarm; Tx power low"."""
    text = f"{request.equipment.model} {request.equipment.serial_number}: " + "; ".join(
        request.symptoms
    )
    if len(text) > MAX_SUMMARY_CHARS:
        text = text[: MAX_SUMMARY_CHARS - 3] + "..."
    return text
