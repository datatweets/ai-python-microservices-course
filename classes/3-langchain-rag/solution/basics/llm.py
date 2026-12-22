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
    return (reply.input_tokens * INPUT_PRICE + reply.output_tokens * OUTPUT_PRICE) / 1_000_000


class Triage(BaseModel):
    """The shape we want back: one alarm code, and the part to check first."""

    alarm: Literal["FAN_FAIL", "REF_LOSS", "VSWR_HIGH", "UNKNOWN"]
    part: str = Field(description="The part to check first, in a few words.")


def triage(message: str) -> Triage:
    """A technician's message in, a checked Triage object out."""
    reply = ask(TRIAGE_ROLE, message, shape=Triage)
    return Triage.model_validate_json(reply.text)
