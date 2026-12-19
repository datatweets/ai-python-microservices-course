"""Lab 3.0: what a model call costs, and how to get an answer in a fixed shape."""

from __future__ import annotations

from typing import Literal  # noqa: F401 (used in a TODO)

from pydantic import BaseModel, Field  # noqa: F401 (used in a TODO)

from basics.model import Reply, ask  # noqa: F401 (used in a TODO)

# gemini-3.5-flash-lite's prices, in dollars per million tokens (checked 2026-12-19).
# Real prices change: check before you budget.
INPUT_PRICE = 0.30
OUTPUT_PRICE = 2.50

TRIAGE_ROLE = (
    "You triage alarms on Motorola SLR 5500 repeaters. Pick the alarm that fits the message "
    "best, or UNKNOWN. Name the part to check first."
)


def cost_usd(reply: Reply) -> float:
    """What this call cost, in dollars."""
    # TODO(lab3.0): Step 3.0.3: tokens in and tokens out, each at its own price.
    raise NotImplementedError(
        "TODO(lab3.0): Step 3.0.3: tokens in and tokens out, each at its own price."
    )


class Triage(BaseModel):
    """The shape we want back: one alarm code, and the part to check first."""

    # TODO(lab3.0): Step 3.0.4: give Triage its two fields, alarm and part.
    # alarm is one of FAN_FAIL, REF_LOSS, VSWR_HIGH, UNKNOWN. part is a short text.
    # your fields go here


def triage(message: str) -> Triage:
    """A technician's message in, a checked Triage object out."""
    # TODO(lab3.0): Step 3.0.4: ask with shape=Triage, then check the JSON with Triage.
    raise NotImplementedError(
        "TODO(lab3.0): Step 3.0.4: ask with shape=Triage, then check the JSON with Triage."
    )
