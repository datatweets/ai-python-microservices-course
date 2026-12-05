"""Models for Class 4: rack-photo checks, transcripts and voice answers. Given code.

As in Class 3, two kinds of models live here:
- `RackCheckAnswer` is what we ask the vision model to fill in (structured output).
- `RackCheck`, `Transcript` and the voice messages are our API contract (camelCase JSON).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from app.models.common import CamelModel
from app.models.diagnosis import DiagnosisResponse, Provider

Verdict = Literal["ok", "miswired", "cannot_tell"]
FindingSeverity = Literal["low", "medium", "high"]
CacheStatus = Literal["hit-exact", "hit-semantic", "miss", "bypass"]

MAX_FINDINGS = 5


class RackFinding(CamelModel):
    """One problem the model sees in the photo."""

    component: Annotated[
        str, Field(max_length=80, description="The part, e.g. 'TX/RX jumpers' or 'fan J7'.")
    ]
    issue: Annotated[str, Field(max_length=400, description="What is wrong, in one sentence.")]
    severity: Annotated[FindingSeverity, Field(description="low, medium or high.")]


# ---- What the vision model fills in (structured output) ----


class RackCheckAnswer(CamelModel):
    """The model's verdict on one rack photo."""

    verdict: Annotated[
        Verdict,
        Field(description="ok, miswired, or cannot_tell if the photo does not show enough."),
    ]
    findings: Annotated[
        list[RackFinding],
        Field(max_length=MAX_FINDINGS, description="Every wiring fault you can see. Empty if ok."),
    ]
    confidence: Annotated[
        float, Field(ge=0.0, le=1.0, description="0..1: how sure you are of the verdict.")
    ]


# ---- Our HTTP contract ----


class RackCheck(CamelModel):
    """POST /api/v1/inspections/{id}/rack-check: the verdict, findings and who answered."""

    verdict: Verdict
    findings: list[RackFinding]
    confidence: float
    model: str
    provider: Provider
    warnings: list[str] = []


class Transcript(CamelModel):
    """What speech-to-text heard in one voice clip."""

    text: str
    duration_seconds: float
    sha256: str  # of the PCM samples (the same value the audio WebSocket reports)
    model: str
    provider: Provider
    warnings: list[str] = []


class VoiceAnswer(CamelModel):
    """The voice WebSocket's final message: what we heard, the answer, and maybe speech."""

    type: Literal["answer"] = "answer"
    transcript: Transcript
    answer: DiagnosisResponse | None = None  # None when no question was heard
    cache: CacheStatus = "bypass"
    audio_base64: str | None = None  # a WAV file, Base64-encoded, when ?tts=true


class VoiceError(CamelModel):
    """Sent just before the voice WebSocket closes because of a problem."""

    type: Literal["error"] = "error"
    code: Literal["too_large", "bad_message", "bad_audio", "upstream_unavailable"]
    detail: str | None = None


# ---- Optional Lab 4.4: WebRTC signalling ----


class WebRtcDescription(CamelModel):
    """An SDP offer (browser -> us) or answer (us -> browser)."""

    sdp: Annotated[str, Field(min_length=10, max_length=20_000)]
    type: Literal["offer", "answer"]
