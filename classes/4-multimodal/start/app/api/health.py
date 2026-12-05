"""Health endpoints for Docker, Kubernetes and load balancers."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import Field

from app.config import Settings, get_settings
from app.db.connection import ping_database
from app.models.common import CamelModel
from app.services.acl_client import AclClientProtocol, get_acl_client
from app.services.cache import cache_check

router = APIRouter(prefix="/health", tags=["health"])

# "ok", "fail" or "skipped"; the cache check says why it fails: "fail: <reason>, <fix>".
CheckResult = str


class LiveStatus(CamelModel):
    """The process is up."""

    status: Literal["ok"] = "ok"


class ReadyStatus(CamelModel):
    """Whether our dependencies answer, one entry per dependency."""

    status: Literal["ok", "degraded"]
    checks: dict[str, CheckResult] = Field(
        description='"ok", "fail" or "skipped" per dependency; "cache" may say "fail: <why>"',
    )


@router.get("/live")
async def live() -> LiveStatus:
    """Liveness: answer 200 as long as the process can serve requests."""
    return LiveStatus()


def get_db_ping() -> Callable[[str], bool]:
    """FastAPI dependency: the function that checks the database (tests swap it)."""
    return ping_database


@router.get("/ready", responses={503: {"model": ReadyStatus}})
async def ready(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    acl: Annotated[AclClientProtocol, Depends(get_acl_client)],
    db_ping: Annotated[Callable[[str], bool], Depends(get_db_ping)],
) -> ReadyStatus:
    """Readiness: 200 if the ACL (http mode) and the database answer, else 503 "degraded".

    The cache (Class 4) is reported too, but never makes us unready: without Redis every
    answer just bypasses the cache. The entry is left out when the cache is switched off.
    """
    if settings.acl_mode == "fake":
        acl_check: CheckResult = "skipped"  # nothing to check: the fake is in-process
    else:
        acl_check = "ok" if await acl.health() else "fail"
    # psycopg blocks, so run the ping on a worker thread (the event loop stays free).
    db_ok = await asyncio.to_thread(db_ping, settings.database_url)
    checks: dict[str, CheckResult] = {"acl": acl_check, "db": "ok" if db_ok else "fail"}
    degraded = "fail" in checks.values()  # decided before the cache: it is optional
    cache = await asyncio.to_thread(cache_check, settings)  # redis-py blocks too
    if cache is not None:
        checks["cache"] = cache
    if degraded:
        response.status_code = 503
        return ReadyStatus(status="degraded", checks=checks)
    return ReadyStatus(status="ok", checks=checks)
