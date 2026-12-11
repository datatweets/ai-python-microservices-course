"""Models for the capstone: verify one visible rack connection. Given code.

Two kinds of models, as in Classes 3 and 4:
- `PortObservations` is what we ask the vision model to fill in: only what it SEES (each
  cable and the labels at its two ends, the empty ports, where the ports are). There is
  no "is it correct?" field on purpose: Python decides that, not the model.
- `ConnectionCheck` is our API contract (camelCase JSON).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from app.models.common import CamelModel
from app.models.diagnosis import Provider
from app.models.inspection import EquipmentModel

ConnectionVerdict = Literal["match", "possible_mismatch", "need_clearer_photo"]

MAX_PORTS = 8
MAX_CABLES = 10
Box2d = Annotated[list[Annotated[int, Field(ge=0, le=1000)]], Field(min_length=4, max_length=4)]


# ---- What the vision model fills in (structured output) ----


class CableObservation(CamelModel):
    """One cable, lead or strap in the photo, and the printed label at each of its ends."""

    cable: Annotated[str, Field(max_length=60, description="e.g. 'red coax jumper, tag TX'.")]
    end_a: Annotated[
        str | None,
        Field(
            max_length=40,
            description="The printed label of the port or part at one end, e.g. 'TX OUT'. "
            "null if this end hangs loose, leaves the photo or can't be read.",
        ),
    ]
    end_b: Annotated[str | None, Field(max_length=40, description="The same, for the other end.")]


class PortBox(CamelModel):
    """Where one labelled port is in the photo."""

    port: Annotated[str, Field(max_length=20)]
    box_2d: Annotated[
        Box2d,
        Field(alias="box_2d", description="[ymin, xmin, ymax, xmax], normalized to 0-1000."),
    ]


class PortObservations(CamelModel):
    """What the vision model sees: the cables, the empty ports, and where the ports are."""

    photo_readable: Annotated[
        bool, Field(description="false if the photo is too blurry, dark or partial to read.")
    ]
    cables: Annotated[list[CableObservation], Field(max_length=MAX_CABLES)]
    empty_ports: Annotated[
        list[str],
        Field(
            max_length=MAX_PORTS,
            description="Labels of the listed ports with nothing plugged in (open socket, "
            "bare pins).",
        ),
    ]
    port_boxes: Annotated[list[PortBox], Field(max_length=MAX_PORTS)]


# ---- Our HTTP contract ----


class SpecCitation(CamelModel):
    """Where the expected wiring comes from: an approved wiring-spec excerpt in data/wiring."""

    id: str  # e.g. "rx-200-wiring-v3.1#tx-out"
    source: str
    version: str
    section: str


class PixelBox(CamelModel):
    """Where the port is in the uploaded photo, in pixels (to draw a box around it)."""

    x: int
    y: int
    width: int
    height: int


class ConnectionCheck(CamelModel):
    """POST /api/v1/inspections/{id}/verify-connection: one port, checked against the spec."""

    verdict: ConnectionVerdict
    model: EquipmentModel
    port: str
    expected: str  # the label the spec says this port's cable ends at
    observed: str | None  # what the photo shows there (None: empty or unreadable)
    reason: str  # one sentence a technician can act on
    citation: SpecCitation
    box: PixelBox | None = None
    vision_model: str
    provider: Provider
    warnings: list[str] = []
