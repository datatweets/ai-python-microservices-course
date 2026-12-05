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
    # TODO(lab1.3): Register a work order and return the response.
    # 1. make_inspection_id(idempotency_key) and compute_priority(body.severity, body.symptoms)
    # 2. await acl.create_work_order(WorkOrderCreate(...), correlation_id=..., idempotency_key=...)
    #    Use the client's Idempotency-Key, or str(inspection_id) if there wasn't one.
    #    build_summary(body) gives you the summary text.
    # 3. return InspectionResponse(...) with status "registered" and received_at = now (UTC).
    raise NotImplementedError("TODO(lab1.3): Register a work order and return the response.")
