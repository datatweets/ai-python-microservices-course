"""HTTP client for the C# Anti-Corruption Layer (ACL), the system of record for work orders.

Rules for calling another team's service (Lesson 1.6):
- always set a timeout,
- retry only what is safe to retry (502/503/504, timeouts, dropped connections), never 4xx,
- send an Idempotency-Key so a retried POST can't create two work orders,
- send the X-Correlation-ID so both teams can find the same request in their logs.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from http import HTTPStatus
from typing import Annotated, Protocol, Self

import httpx
from fastapi import Depends, Request
from tenacity import (  # noqa: F401 (used in a TODO)
    AsyncRetrying,
    RetryCallState,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.config import Settings, get_settings
from app.errors import UnknownSiteError, UpstreamUnavailableError  # noqa: F401 (used in a TODO)
from app.logging import get_logger
from app.middleware import CORRELATION_HEADER  # noqa: F401 (used in a TODO)
from app.models.inspection import WorkOrder, WorkOrderCreate
from app.services.fake_acl import FakeAclClient

WORK_ORDERS_PATH = "/acl/v1/work-orders"
HEALTH_PATH = "/acl/v1/health"
IDEMPOTENCY_HEADER = "Idempotency-Key"

# Chaos headers understood by the mock C# ACL (see mock-acl/README.md).
MOCK_CHAOS_HEADERS = ("X-Mock-Fail-Times", "X-Mock-Delay-Ms")

# Status codes that mean "the server is busy or restarting, try again later".
RETRYABLE_STATUS = {502, 503, 504}


class RetryableStatusError(Exception):
    """The ACL answered 502, 503 or 504. Raised so the retry policy can catch it."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"ACL answered {status_code}")


# Errors worth another attempt. httpx.TransportError covers timeouts and refused connections.
RETRYABLE_ERRORS = (httpx.TransportError, RetryableStatusError)

logger = get_logger(__name__)


def describe_failure(error: BaseException | None) -> str:
    """Short text for a failed attempt: "503 Service Unavailable" or "ReadTimeout"."""
    if isinstance(error, RetryableStatusError):
        return f"{error.status_code} {HTTPStatus(error.status_code).phrase}"
    return type(error).__name__


def log_retry(retry_state: RetryCallState) -> None:
    """tenacity `before_sleep` hook: log one line per failed attempt, before waiting.

    Example: ACL attempt 1/3 failed (503 Service Unavailable); retrying in 0.20s
    correlation_id=abc-123. Like Polly's onRetry callback in .NET.
    """
    stop = retry_state.retry_object.stop
    max_attempts = getattr(stop, "max_attempt_number", "?")
    error = retry_state.outcome.exception() if retry_state.outcome else None
    wait_seconds = retry_state.next_action.sleep if retry_state.next_action else 0.0
    correlation_id = retry_state.kwargs.get("correlation_id", "-")
    logger.warning(
        f"ACL attempt {retry_state.attempt_number}/{max_attempts} failed "
        f"({describe_failure(error)}); retrying in {wait_seconds:.2f}s "
        f"correlation_id={correlation_id}"
    )


def give_up(attempts: int, correlation_id: str) -> UpstreamUnavailableError:
    """Log the final "giving up" line and return the 503 error for you to raise."""
    logger.error(f"ACL gave up after {attempts} attempts correlation_id={correlation_id}")
    return UpstreamUnavailableError(
        f"The work-order system did not answer after {attempts} attempts."
    )


class AclClientProtocol(Protocol):
    """What the app needs from an ACL client. Like an `IAclClient` interface in C#."""

    async def create_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Register a work order and return it."""
        ...

    async def health(self) -> bool:
        """Return True if the ACL answers its health check."""
        ...


class AclClient:
    """Real client: httpx.AsyncClient + tenacity retries (tenacity is Python's Polly)."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 2.0,
        max_attempts: int = 3,
        backoff_seconds: float = 0.2,
        transport: httpx.AsyncBaseTransport | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        # One AsyncClient reuses connections, like one shared HttpClient in .NET.
        # `extra_headers` go on every call, including retries (used for the dev chaos headers).
        self._http = httpx.AsyncClient(
            base_url=base_url, timeout=timeout_seconds, transport=transport, headers=extra_headers
        )
        self._max_attempts = max_attempts
        self._backoff_seconds = backoff_seconds  # tests pass 0 to keep them fast

    @classmethod
    def from_settings(
        cls, settings: Settings, extra_headers: Mapping[str, str] | None = None
    ) -> Self:
        """Build a client from the app settings."""
        return cls(
            settings.acl_base_url,
            timeout_seconds=settings.acl_timeout_seconds,
            max_attempts=settings.acl_max_attempts,
            extra_headers=extra_headers,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close pooled connections (like disposing an HttpClient)."""
        await self._http.aclose()

    async def health(self) -> bool:
        """Return True if GET /acl/v1/health answers 200."""
        try:
            response = await self._http.get(HEALTH_PATH)
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    async def create_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Register a work order, retrying only when that is safe."""
        retrying = AsyncRetrying(
            stop=stop_after_attempt(self._max_attempts),
            # Exponential backoff with jitter: about 0.2 s, 0.4 s, 0.8 s ... plus a random bit,
            # so many clients don't all retry at the same moment.
            # (Class 2 pins tenacity 9.1.x, which google-genai needs; there it's `initial=`.)
            wait=wait_exponential_jitter(
                initial=self._backoff_seconds, jitter=self._backoff_seconds
            ),
            retry=retry_if_exception_type(RETRYABLE_ERRORS),
            reraise=True,  # give us the last real error, not tenacity's RetryError
            before_sleep=log_retry,  # one log line per retry, with the correlation id
        )
        try:
            return await retrying(
                self._post_work_order,
                req,
                correlation_id=correlation_id,
                idempotency_key=idempotency_key,
            )
        except RETRYABLE_ERRORS as exc:
            raise give_up(self._max_attempts, correlation_id) from exc

    async def _post_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Make one POST attempt and translate the ACL's answer."""
        response = await self._http.post(
            WORK_ORDERS_PATH,
            json=req.model_dump(mode="json"),  # camelCase, because CamelModel dumps by alias
            headers={IDEMPOTENCY_HEADER: idempotency_key, CORRELATION_HEADER: correlation_id},
        )
        if response.status_code in RETRYABLE_STATUS:
            raise RetryableStatusError(response.status_code)
        if response.status_code == 404:
            raise UnknownSiteError(f"Site {req.site_id} is not registered.")
        response.raise_for_status()  # other 4xx/5xx: a bug on our side -> 500 internal-error
        return WorkOrder.model_validate(response.json())


def chaos_headers(request_headers: Mapping[str, str], settings: Settings) -> dict[str, str]:
    """TEACHING/DEBUG AID ONLY: copy the mock ACL's chaos headers from our caller, in dev only.

    With this, `curl -H "X-Mock-Fail-Times: 2" ... /api/v1/inspections` makes the mock ACL
    fail twice, and you can watch our retries in its log. Outside "dev" (for example
    FIELDASSIST_ENVIRONMENT=prod) nothing is forwarded, so callers can never inject test
    behavior into a real system.
    """
    if settings.environment != "dev":
        return {}
    return {name: request_headers[name] for name in MOCK_CHAOS_HEADERS if name in request_headers}


async def get_acl_client(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[AclClientProtocol]:
    """FastAPI dependency: the fake in "fake" mode, the real HTTP client in "http" mode.

    `yield` makes this a scoped dependency: code after it runs when the request ends,
    like a scoped service being disposed in ASP.NET Core.
    """
    if settings.acl_mode == "fake":
        yield FakeAclClient()
        return
    debug_headers = chaos_headers(request.headers, settings)  # empty unless environment == "dev"
    async with AclClient.from_settings(settings, extra_headers=debug_headers) as client:
        yield client
