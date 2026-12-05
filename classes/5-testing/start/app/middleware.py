"""Correlation-ID middleware: one id per request, echoed back and stamped on every log line.

A correlation id lets you follow one technician's request through our logs, the
C# ACL's logs and back. Middleware here works like `app.Use(async (ctx, next) => ...)`.
"""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response, WebSocket

from app.logging import correlation_id_var, get_logger  # noqa: F401 (used in a TODO)

CORRELATION_HEADER = "X-Correlation-ID"

# Accept only short, boring ids so nobody can inject odd text into our logs or headers.
VALID_CORRELATION_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")

logger = get_logger(__name__)

CallNext = Callable[[Request], Awaitable[Response]]


def resolve_correlation_id(header_value: str | None) -> str:
    """Return the caller's correlation id if it is valid, otherwise a new uuid4 string."""
    if header_value and VALID_CORRELATION_ID.fullmatch(header_value):
        return header_value
    return str(uuid.uuid4())


def get_correlation_id(request: Request) -> str:
    """Return this request's correlation id. Use it with Depends(get_correlation_id)."""
    correlation_id = getattr(request.state, "correlation_id", None)
    if correlation_id is None:
        # The middleware normally sets it. This fallback keeps endpoints working without it.
        correlation_id = str(uuid.uuid4())
        request.state.correlation_id = correlation_id
    return correlation_id


async def bind_websocket_correlation_id(websocket: WebSocket) -> str:
    """WebSockets skip HTTP middleware: give the socket's log lines a correlation id too.

    Use it as a route dependency. It must be async: an async dependency runs in the
    socket's own task, so the ContextVar it sets is still set in the handler.
    """
    correlation_id = resolve_correlation_id(websocket.headers.get(CORRELATION_HEADER))
    correlation_id_var.set(correlation_id)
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
    started = time.perf_counter()
    correlation_id = resolve_correlation_id(request.headers.get(CORRELATION_HEADER))
    request.state.correlation_id = correlation_id
    # .set() returns a token so we can put the old value back when the request ends.
    token = correlation_id_var.set(correlation_id)
    try:
        response = await call_next(request)
        response.headers[CORRELATION_HEADER] = correlation_id
        log_request(request, response.status_code, started)
        return response
    finally:
        correlation_id_var.reset(token)
