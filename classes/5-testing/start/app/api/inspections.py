"""POST /api/v1/inspections: validate the intake, compute a priority, register a work order."""

from __future__ import annotations

from datetime import UTC, datetime  # noqa: F401 (used in a TODO)
from typing import Annotated

from fastapi import APIRouter, Depends, Header

from app.errors import problem_responses
from app.middleware import get_correlation_id
from app.models.inspection import (  # noqa: F401 (some names are used in a TODO)
    InspectionRequest,
    InspectionResponse,
    WorkOrderCreate,
)
from app.services.acl_client import AclClientProtocol, get_acl_client
from app.services.triage import build_summary, compute_priority, make_inspection_id  # noqa: F401 (used in a TODO)

router = APIRouter(prefix="/api/v1/inspections", tags=["inspections"])


@router.post(
    "",
    status_code=201,
    responses=problem_responses(422, 503),
    summary="Register a field inspection",
)
async def create_inspection(
    body: InspectionRequest,
    acl: Annotated[AclClientProtocol, Depends(get_acl_client)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)] = None,
) -> InspectionResponse:
    """Validate an inspection, give it a priority and open a work order in the C# ACL.

    Send the same `Idempotency-Key` again (e.g. after a timeout) and you get the same
    `inspectionId` and work order back, instead of a duplicate.
    """
    # FastAPI has already validated `body` (or returned 422) before this line runs,
    # like [ApiController] model validation in ASP.NET Core.
    inspection_id = make_inspection_id(idempotency_key)
    priority = compute_priority(body.severity, body.symptoms)
    work_order = await acl.create_work_order(
        WorkOrderCreate(
            inspection_id=inspection_id,
            site_id=body.site_id,
            equipment_serial=body.equipment.serial_number,
            priority=priority,
            summary=build_summary(body),
        ),
        correlation_id=correlation_id,
        # No key from the client? The inspection id is still unique, so the ACL can
        # de-duplicate our own retries.
        idempotency_key=idempotency_key or str(inspection_id),
    )
    return InspectionResponse(
        inspection_id=inspection_id,
        status="registered",
        priority=priority,
        work_order_id=work_order.work_order_id,
        received_at=datetime.now(UTC),
        correlation_id=correlation_id,
    )
