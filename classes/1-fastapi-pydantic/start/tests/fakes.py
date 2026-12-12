"""Test doubles and small builders shared by the tests."""

from __future__ import annotations

import copy
import io
from typing import Any

from PIL import Image

from app.errors import UpstreamUnavailableError
from app.models.inspection import WorkOrder, WorkOrderCreate
from app.services.fake_acl import FakeAclClient

__all__ = ["FakeAclClient", "UnavailableAclClient", "make_jpeg", "make_png", "valid_inspection"]

VALID_INSPECTION: dict[str, Any] = {
    "siteId": "SITE-0042",
    "technicianId": "TECH-0007",
    "equipment": {"model": "SLR5500", "serialNumber": "524TQK0042", "firmwareVersion": "R02.07.00"},
    "symptoms": ["Fan alarm", "Tx power low"],
    "severity": "high",
    "observedAt": "2026-11-20T08:15:00Z",
    "notes": "Alarm started after storm.",
}


def valid_inspection(**overrides: Any) -> dict[str, Any]:
    """A valid InspectionRequest body (camelCase JSON). Pass overrides to change fields."""
    body = copy.deepcopy(VALID_INSPECTION)
    body.update(overrides)
    return body


class UnavailableAclClient(FakeAclClient):
    """An ACL that is always down, as if every retry timed out."""

    async def create_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Always fail with a 503-style error."""
        raise UpstreamUnavailableError("The work-order system did not answer after 3 attempts.")

    async def health(self) -> bool:
        """Always unhealthy."""
        return False


def make_jpeg(width: int = 24, height: int = 16) -> bytes:
    """A small, real JPEG image made in memory."""
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color=(200, 120, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


def make_png(width: int = 40, height: int = 30) -> bytes:
    """A small, real PNG image made in memory."""
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color=(30, 90, 160)).save(buffer, format="PNG")
    return buffer.getvalue()
