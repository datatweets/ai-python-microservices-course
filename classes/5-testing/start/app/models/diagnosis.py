"""Models for POST /api/v1/diagnose and for the model's structured output. Given code.

Two kinds of models live here:
- `DiagnosisAnswer` (+ `DiagnosisStep`, `TriageHint`) is what we ask the LLM to fill in.
  LangChain turns it into a JSON schema, and Gemini must answer in exactly that shape.
- `DiagnosisRequest` and `DiagnosisResponse` are our HTTP contract (camelCase JSON).
"""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from app.models.common import CamelModel
from app.models.inspection import EquipmentModel, Symptom
from app.models.knowledge import KnowledgeSource

Provider = Literal["fake", "recorded", "gemini"]
DiagnosisStatus = Literal["answered", "insufficient_evidence"]
AlarmCode = Literal[
    "FAN_FAIL",
    "PA_TEMP_HIGH",
    "VSWR_HIGH",
    "TX_POWER_LOW",
    "RX_NO_SIGNAL",
    "REF_LOSS",
    "AC_FAIL",
    "UNKNOWN",
]

MAX_STEPS = 6


# ---- What the LLM fills in (structured output) ----


class DiagnosisStep(CamelModel):
    """One thing the technician should do, with the sources that say so."""

    order: Annotated[int, Field(ge=1, description="1 for the first step, then 2, 3, ...")]
    action: Annotated[
        str, Field(max_length=400, description="One short instruction, taken from the sources.")
    ]
    citations: Annotated[
        list[str],
        Field(description='The id="..." values of the sources behind this step, copied exactly.'),
    ]


class DiagnosisAnswer(CamelModel):
    """The model's answer: a summary, the steps, and whether the evidence was enough."""

    summary: Annotated[
        str, Field(max_length=600, description="One or two sentences: the likely cause.")
    ]
    steps: Annotated[
        list[DiagnosisStep],
        Field(max_length=MAX_STEPS, description="At most 6 steps. Empty if evidence is lacking."),
    ]
    insufficient_evidence: Annotated[
        bool,
        Field(description="true if the sources do not answer the question. Then steps is empty."),
    ]


class TriageHint(CamelModel):
    """Lab 3.1: a first guess at the alarm and the part involved, from symptoms only."""

    likely_alarm: Annotated[AlarmCode, Field(description="The alarm code that best fits.")]
    component: Annotated[str, Field(description="The part to look at first, e.g. 'fan module'.")]
    reason: Annotated[str, Field(max_length=200, description="One short sentence: why.")]


# ---- Our HTTP contract ----

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


class DiagnosisRequest(CamelModel):
    """A technician's question about one piece of equipment."""

    inspection_id: UUID | None = None
    model: EquipmentModel
    symptoms: Annotated[list[Symptom], Field(max_length=10)] = []
    question: Question


class Citation(CamelModel):
    """Where a step came from: enough for a client to show and link the source."""

    chunk_id: str
    doc_id: str
    section: str
    version: str | None = None
    source: KnowledgeSource


class Usage(CamelModel):
    """Tokens used by the model call, and what they cost (or would cost) on live Gemini."""

    input_tokens: int = 0
    output_tokens: int = 0
    est_cost_usd: float = 0.0
    # Day 4: true when the answer came from the Redis cache (then no tokens were spent).
    cached: bool = False


class DiagnosisResponse(CamelModel):
    """Cited, step-by-step guidance, or a safe "not enough evidence" answer."""

    answer_id: str
    status: DiagnosisStatus
    summary: str
    steps: list[DiagnosisStep]
    citations: list[Citation]
    warnings: list[str]
    usage: Usage
    provider: Provider
