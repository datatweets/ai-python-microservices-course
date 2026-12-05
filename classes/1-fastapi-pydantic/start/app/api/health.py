"""Health endpoints for Docker, Kubernetes and load balancers."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response

from app.config import Settings, get_settings
from app.models.common import CamelModel
from app.services.acl_client import AclClientProtocol, get_acl_client

router = APIRouter(prefix="/health", tags=["health"])

CheckResult = Literal["ok", "fail", "skipped"]


class LiveStatus(CamelModel):
    """The process is up."""

    status: Literal["ok"] = "ok"


class ReadyStatus(CamelModel):
    """Whether our dependencies answer, one entry per dependency."""

    status: Literal["ok", "degraded"]
    checks: dict[str, CheckResult]


@router.get("/live")
async def live() -> LiveStatus:
    """Liveness: answer 200 as long as the process can serve requests."""
    return LiveStatus()


@router.get("/ready", responses={503: {"model": ReadyStatus}})
async def ready(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    acl: Annotated[AclClientProtocol, Depends(get_acl_client)],
) -> ReadyStatus:
    """Readiness: 200 if the ACL answers (http mode), 503 "degraded" if it doesn't."""
    if settings.acl_mode == "fake":
        acl_check: CheckResult = "skipped"  # nothing to check: the fake is in-process
    else:
        acl_check = "ok" if await acl.health() else "fail"

    if acl_check == "fail":
        response.status_code = 503
        return ReadyStatus(status="degraded", checks={"acl": acl_check})
    return ReadyStatus(status="ok", checks={"acl": acl_check})
