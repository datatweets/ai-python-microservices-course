"""Correlation-ID middleware: one id per request, echoed back and stamped on every log line.

A correlation id lets you follow one technician's request through our logs, the
C# ACL's logs and back. Middleware here works like `app.Use(async (ctx, next) => ...)`.
"""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from app.logging import correlation_id_var, get_logger  # noqa: F401 (used in a TODO)

CORRELATION_HEADER = "X-Correlation-ID"

# Accept only short, boring ids so nobody can inject odd text into our logs or headers.
VALID_CORRELATION_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")

logger = get_logger(__name__)

CallNext = Callable[[Request], Awaitable[Response]]


def resolve_correlation_id(header_value: str | None) -> str:
    """Return the caller's correlation id if it is valid, otherwise a new uuid4 string."""
    # TODO(lab1.4): Return the header if valid, else a new uuid4.
    # Valid = VALID_CORRELATION_ID.fullmatch(header_value) matches (1-64 of A-Z a-z 0-9 -).
    # A missing header arrives as None.
    raise NotImplementedError("TODO(lab1.4): Return the header if valid, else a new uuid4.")


def get_correlation_id(request: Request) -> str:
    """Return this request's correlation id. Use it with Depends(get_correlation_id)."""
    correlation_id = getattr(request.state, "correlation_id", None)
    if correlation_id is None:
        # The middleware normally sets it. This fallback keeps endpoints working without it.
        correlation_id = str(uuid.uuid4())
        request.state.correlation_id = correlation_id
    return correlation_id


def log_request(request: Request, status_code: int, started: float) -> None:
    """Write one log line per request: method, path, status and duration."""
    fields = {
        "method": request.method,
        "path": request.url.path,
        "status": status_code,
        "durationMs": round((time.perf_counter() - started) * 1000, 1),
    }
    logger.info("request handled", extra={"fields": fields})


async def correlation_id_middleware(request: Request, call_next: CallNext) -> Response:
    """Give every request a correlation id, echo it in the response and log the request."""
    # TODO(lab1.4): Resolve the id, store it, call the endpoint, echo the header and log.
    # 1. resolve_correlation_id(request.headers.get(CORRELATION_HEADER))
    # 2. save it on request.state.correlation_id and in correlation_id_var (for log lines)
    # 3. response = await call_next(request); set response.headers[CORRELATION_HEADER]
    # 4. log_request(request, response.status_code, started) and return the response
    return await call_next(request)  # pass-through until you finish this TODO
