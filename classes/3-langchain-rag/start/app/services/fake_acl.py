"""An in-process stand-in for the C# ACL: the app runs and tests pass with nothing else running."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.errors import UnknownSiteError
from app.models.inspection import WorkOrder, WorkOrderCreate

# The one site id the fake treats as "not registered", to test the error path.
UNKNOWN_SITE_ID = "SITE-9999"


@dataclass
class RecordedCall:
    """One call made to the fake, so tests can check what the app sent."""

    request: WorkOrderCreate
    correlation_id: str
    idempotency_key: str


@dataclass
class FakeAclClient:
    """Deterministic fake: the same idempotency key always gives the same work-order id.

    It has the same methods as AclClient, so the app can't tell them apart
    (duck typing; in C# you'd have both implement an IAclClient interface).
    """

    calls: list[RecordedCall] = field(default_factory=list)

    async def create_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Pretend to register a work order."""
        # The real ACL answers 400 without a key. Fail loudly here too, with a hint.
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise TypeError(
                "idempotency_key must be a string. Use idempotency_key or str(inspection_id)"
            )
        self.calls.append(RecordedCall(req, correlation_id, idempotency_key))
        if req.site_id == UNKNOWN_SITE_ID:
            raise UnknownSiteError(f"Site {req.site_id} is not registered.")
        return WorkOrder(
            work_order_id=work_order_id_for(idempotency_key),
            status="open",
            created_at=datetime.now(UTC),
        )

    async def health(self) -> bool:
        """The fake is always healthy."""
        return True


def work_order_id_for(idempotency_key: str) -> str:
    """Make a stable "WO-" + 6 digits id from the idempotency key."""
    digest = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
    return f"WO-{int(digest, 16) % 1_000_000:06d}"
