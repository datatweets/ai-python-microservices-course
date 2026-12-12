"""Inspection intake models (our API) and work-order models (the C# ACL's API)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta  # noqa: F401 (used in a TODO)
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, StringConstraints, field_validator

from app.models.common import CamelModel

# Phones and laptops in the field drift a little. Allow this much "future" before rejecting.
CLOCK_SKEW = timedelta(minutes=2)


class Severity(StrEnum):
    """How bad the technician thinks it is. A StrEnum serializes as its value, e.g. "high"."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Priority(StrEnum):
    """Work-order priority. P1 is the most urgent."""

    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class EquipmentModel(StrEnum):
    """Repeater models we support: Northwind's sites run the Motorola SLR 5500.

    One member is enough to reject anything else ("SLR8000" -> 422), and a second model
    later is one new line.
    """

    SLR_5500 = "SLR5500"


# Annotated[type, constraints] is like putting [RegularExpression] / [StringLength] on a property.
SiteId = Annotated[str, StringConstraints(pattern=r"^SITE-\d{4}$")]
TechnicianId = Annotated[str, StringConstraints(pattern=r"^TECH-\d{4}$")]
# A serial looks like 524TQK0042: 3 digits, 3 capital letters, 4 digits.
SerialNumber = Annotated[str, StringConstraints(pattern=r"^\d{3}[A-Z]{3}\d{4}$")]
# Firmware looks like R02.07.00.
FirmwareVersion = Annotated[str, StringConstraints(pattern=r"^R\d{2}\.\d{2}\.\d{2}$")]
Symptom = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]


def clean_symptoms(symptoms: list[str]) -> list[str]:
    """Tidy symptom texts: trim, squeeze inner spaces, and drop repeats (ignoring case)."""
    # TODO(lab1.3): Trim, squeeze spaces and drop repeated symptoms.
    # Repeats are compared ignoring case; keep the first one you see, in the original order.
    # Hint: " ".join(text.split()) trims and squeezes spaces in one go.
    # Hint: remember the lowercase versions you have already seen in a set.
    raise NotImplementedError("TODO(lab1.3): Trim, squeeze spaces and drop repeated symptoms.")


def ensure_not_in_future(observed_at: datetime, *, now: datetime | None = None) -> datetime:
    """Return `observed_at` unchanged, or raise ValueError if it is in the future."""
    # TODO(lab1.3): Raise ValueError if observed_at is in the future.
    # "In the future" means later than now + CLOCK_SKEW.
    # Hint: use `now or datetime.now(UTC)` so tests can pass in a fixed "now".
    raise NotImplementedError("TODO(lab1.3): Raise ValueError if observed_at is in the future.")


class Equipment(CamelModel):
    """The unit the technician is looking at."""

    model: EquipmentModel
    serial_number: SerialNumber
    firmware_version: FirmwareVersion


class InspectionRequest(CamelModel):
    """What a technician sends to POST /api/v1/inspections."""

    site_id: SiteId
    technician_id: TechnicianId  # an id, never a person's name (privacy)
    equipment: Equipment
    symptoms: Annotated[list[Symptom], Field(min_length=1, max_length=10)]
    severity: Severity
    observed_at: AwareDatetime  # must include a time zone, e.g. "...Z" or "+01:00"
    notes: Annotated[str | None, Field(max_length=2000)] = None

    # A field_validator runs after the built-in checks above, like IValidatableObject.Validate.
    # Raising ValueError inside it becomes a normal 422 validation error.
    @field_validator("symptoms")
    @classmethod
    def _clean_symptoms(cls, value: list[str]) -> list[str]:
        """Run the symptom clean-up on every request."""
        # TODO(lab1.3): Return clean_symptoms(value) so every request gets tidy symptoms.
        return value  # stub: returns the symptoms unchanged until you finish this TODO

    @field_validator("observed_at")
    @classmethod
    def _not_in_future(cls, value: datetime) -> datetime:
        """Reject observations from the future."""
        # TODO(lab1.3): Return ensure_not_in_future(value) so future times are rejected.
        return value  # stub: accepts any time until you finish this TODO


class InspectionResponse(CamelModel):
    """What POST /api/v1/inspections returns (201)."""

    inspection_id: UUID
    status: str = "registered"
    priority: Priority
    work_order_id: str
    received_at: datetime
    correlation_id: str


# ---- The C# ACL's contract (see mock-acl/README.md) ----


class WorkOrderCreate(CamelModel):
    """Body we POST to the ACL at /acl/v1/work-orders."""

    inspection_id: UUID
    site_id: str
    equipment_serial: str
    priority: Priority
    summary: str


class WorkOrder(CamelModel):
    """What the ACL returns. We read it tolerantly: new fields from the C# side are ignored."""

    # "Be liberal in what you accept" from an upstream we don't own.
    model_config = ConfigDict(extra="ignore")

    work_order_id: Annotated[str, Field(pattern=r"^WO-\d{6}$")]
    status: str
    created_at: datetime
