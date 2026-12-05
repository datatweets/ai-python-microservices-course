"""Lab 1.4: contracts. Correlation ids, ProblemDetails errors and the C# ACL client.

The ACL tests are *consumer contract tests*: respx stands in for the C# service and
records exactly what our client sent. No network is used.

Tests that go over HTTP first call the helper they rely on (for example
`resolve_correlation_id`), so an unfinished helper shows up as "NOT DONE YET".
"""

from __future__ import annotations

import json
import logging
import uuid

import httpx
import pytest
import respx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.config import Settings
from app.errors import (
    UnknownSiteError,
    UpstreamUnavailableError,
    field_path,
    handle_unexpected_error,
)
from app.middleware import resolve_correlation_id
from app.models.inspection import Priority, WorkOrderCreate
from app.services.acl_client import AclClient, chaos_headers
from tests.fakes import valid_inspection

pytestmark = pytest.mark.lab1_4

ACL_URL = "http://acl.test"
WORK_ORDERS = f"{ACL_URL}/acl/v1/work-orders"
WORK_ORDER_JSON = {
    "workOrderId": "WO-000123",
    "status": "open",
    "createdAt": "2026-11-27T09:00:00Z",
}


def make_request(path: str = "/somewhere") -> Request:
    """A bare Starlette Request, for calling a handler directly."""
    return Request(
        {"type": "http", "method": "GET", "path": path, "headers": [], "query_string": b""}
    )


def work_order_request() -> WorkOrderCreate:
    """A valid body for the ACL."""
    return WorkOrderCreate(
        inspection_id=uuid.UUID("9c56782b-d4e9-529a-9d78-4ddeaa712fc6"),
        site_id="SITE-0042",
        equipment_serial="NW-7Q2K9P4M",
        priority=Priority.P2,
        summary="RX-200 NW-7Q2K9P4M: PA fan alarm",
    )


def acl_client(max_attempts: int = 3) -> AclClient:
    """A real AclClient with no backoff wait, so retry tests stay fast."""
    return AclClient(ACL_URL, timeout_seconds=0.5, max_attempts=max_attempts, backoff_seconds=0)


@pytest.fixture
def error_app(app: FastAPI) -> FastAPI:
    """The real app plus three test-only routes that raise errors on purpose."""

    async def unknown_site() -> None:
        raise UnknownSiteError("Site SITE-9999 is not registered.")

    async def upstream_down() -> None:
        raise UpstreamUnavailableError("The work-order system did not answer after 3 attempts.")

    async def crash() -> None:
        raise RuntimeError("secret internal detail")

    app.add_api_route("/test/unknown-site", unknown_site)
    app.add_api_route("/test/upstream-down", upstream_down)
    app.add_api_route("/test/crash", crash)
    return app


# ---- Correlation ids (app/middleware.py) ----


def test_resolve_correlation_id_keeps_good_ids_and_replaces_bad_ones() -> None:
    assert resolve_correlation_id("abc-123-XYZ") == "abc-123-XYZ", "A valid id is kept as-is"
    for bad in [None, "", "has spaces", "semi;colon", "x" * 65]:
        new_id = resolve_correlation_id(bad)
        assert new_id != bad, f"{bad!r} is not a valid id; return a new uuid4 instead"
        assert uuid.UUID(new_id).version == 4, "Make new ids with str(uuid.uuid4())"


def test_response_echoes_the_correlation_id(client: TestClient) -> None:
    resolve_correlation_id("abc-123")  # your helper runs first
    response = client.get("/health/live", headers={"X-Correlation-ID": "abc-123"})
    assert response.headers.get("X-Correlation-ID") == "abc-123", (
        "Echo the id: set response.headers[CORRELATION_HEADER] in correlation_id_middleware"
    )


def test_missing_correlation_id_gets_a_new_one(client: TestClient) -> None:
    resolve_correlation_id(None)  # your helper runs first
    first = client.get("/health/live").headers.get("X-Correlation-ID")
    second = client.get("/health/live").headers.get("X-Correlation-ID")
    assert first and second, "Every response needs an X-Correlation-ID header"
    assert first != second, "Each request without a header gets its own new id"


# ---- ProblemDetails errors (app/errors.py) ----


def test_field_path_builds_camel_case_dotted_paths() -> None:
    assert field_path(("body", "equipment", "serialNumber")) == "equipment.serialNumber"
    assert field_path(("body", "symptoms", 0)) == "symptoms[0]", "List indexes look like [0]"
    assert field_path(("body", "site_id")) == "siteId", "snake_case parts become camelCase"
    assert field_path(("query", "limit")) == "limit"


def test_invalid_inspection_returns_problem_details(client: TestClient) -> None:
    field_path(("body", "siteId"))  # your helper runs first
    body = valid_inspection(siteId="site-42")
    body["equipment"]["serialNumber"] = "123"
    response = client.post("/api/v1/inspections", json=body)
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json", (
        "Got FastAPI's default error body. Register handle_validation_error for "
        "RequestValidationError in register_error_handlers"
    )
    problem = response.json()
    assert problem["type"] == "https://fielddx.example/problems/validation-error"
    assert problem["detail"] == "2 fields failed validation"
    fields = {error["field"] for error in problem["errors"]}
    assert fields == {"siteId", "equipment.serialNumber"}, f"Wrong field paths: {fields}"


def test_app_errors_become_problem_details_with_correlation_id(error_app: FastAPI) -> None:
    resolve_correlation_id("trace-42")  # your helper runs first
    with TestClient(error_app) as client:
        response = client.get("/test/unknown-site", headers={"X-Correlation-ID": "trace-42"})
    assert response.status_code == 422
    problem = response.json()
    assert problem["type"].endswith("/unknown-site")
    assert problem["instance"] == "/test/unknown-site"
    assert problem["correlationId"] == "trace-42", (
        "The body should carry the id from the X-Correlation-ID header (set by the middleware)"
    )


def test_upstream_unavailable_becomes_503_problem(error_app: FastAPI) -> None:
    with TestClient(error_app) as client:
        response = client.get("/test/upstream-down")
    assert response.status_code == 503
    assert response.json()["type"].endswith("/upstream-unavailable")


async def test_unexpected_errors_become_500_without_internals(error_app: FastAPI) -> None:
    direct = await handle_unexpected_error(make_request("/test/crash"), RuntimeError("boom"))
    assert direct.status_code == 500  # your handler runs first
    # raise_server_exceptions=False: show us the response instead of re-raising the error.
    with TestClient(error_app, raise_server_exceptions=False) as client:
        response = client.get("/test/crash")
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json", (
        "Register handle_unexpected_error for Exception in register_error_handlers"
    )
    assert response.json()["type"].endswith("/internal-error")
    assert "secret internal detail" not in response.text, "Never put the exception text in the body"


# ---- The ACL client (app/services/acl_client.py) ----


@respx.mock
async def test_acl_client_sends_headers_and_camel_case_body() -> None:
    route = respx.post(WORK_ORDERS).mock(return_value=httpx.Response(201, json=WORK_ORDER_JSON))
    async with acl_client() as client:
        work_order = await client.create_work_order(
            work_order_request(), correlation_id="trace-1", idempotency_key="key-1"
        )
    assert work_order.work_order_id == "WO-000123"
    sent = route.calls.last.request
    assert sent.headers.get("Idempotency-Key") == "key-1", "Send the Idempotency-Key header"
    assert sent.headers.get("X-Correlation-ID") == "trace-1", "Send the X-Correlation-ID header"
    body = json.loads(sent.content)
    assert set(body) == {"inspectionId", "siteId", "equipmentSerial", "priority", "summary"}, (
        f"The ACL expects camelCase JSON; you sent {sorted(body)}"
    )


@respx.mock
async def test_acl_client_retries_503_then_succeeds() -> None:
    route = respx.post(WORK_ORDERS).mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(503),
            httpx.Response(201, json=WORK_ORDER_JSON),
        ]
    )
    async with acl_client(max_attempts=3) as client:
        work_order = await client.create_work_order(
            work_order_request(), correlation_id="trace-2", idempotency_key="key-2"
        )
    assert work_order.work_order_id == "WO-000123"
    assert route.call_count == 3, f"Expected 2 retries after two 503s, saw {route.call_count} calls"
    keys = {call.request.headers.get("Idempotency-Key") for call in route.calls}
    assert keys == {"key-2"}, "Every retry must reuse the same Idempotency-Key"


@respx.mock
async def test_acl_client_logs_each_retry_with_the_correlation_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    respx.post(WORK_ORDERS).mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(503),
            httpx.Response(201, json=WORK_ORDER_JSON),
        ]
    )
    # logger="app": capture our app's log lines (they don't go to the root logger).
    with caplog.at_level(logging.WARNING, logger="app"):
        async with acl_client(max_attempts=3) as client:
            await client.create_work_order(
                work_order_request(), correlation_id="trace-log", idempotency_key="key-log"
            )
    retry_lines = [r.getMessage() for r in caplog.records if "retrying in" in r.getMessage()]
    assert len(retry_lines) == 2, (
        f"Expected 2 retry log lines, got {retry_lines}. Pass before_sleep=log_retry"
    )
    assert retry_lines[0].startswith("ACL attempt 1/3 failed (503 Service Unavailable)")
    assert all("correlation_id=trace-log" in line for line in retry_lines)


@respx.mock
async def test_acl_client_never_retries_404_and_raises_unknown_site() -> None:
    problem = {"type": "about:blank", "title": "Unknown site", "status": 404}
    route = respx.post(WORK_ORDERS).mock(return_value=httpx.Response(404, json=problem))
    async with acl_client() as client:
        with pytest.raises(UnknownSiteError):
            await client.create_work_order(
                work_order_request(), correlation_id="trace-3", idempotency_key="key-3"
            )
    assert route.call_count == 1, "Never retry a 4xx: the answer won't change"


@respx.mock
async def test_acl_client_gives_up_after_timeouts_with_503() -> None:
    route = respx.post(WORK_ORDERS).mock(side_effect=httpx.ReadTimeout("too slow"))
    async with acl_client(max_attempts=3) as client:
        with pytest.raises(UpstreamUnavailableError) as info:
            await client.create_work_order(
                work_order_request(), correlation_id="trace-4", idempotency_key="key-4"
            )
    assert route.call_count == 3, f"Expected 3 attempts, saw {route.call_count}"
    assert info.value.status == 503
    assert info.value.type_slug == "upstream-unavailable"


def test_chaos_headers_are_forwarded_in_dev_only() -> None:
    incoming = {"X-Mock-Fail-Times": "2", "X-Mock-Delay-Ms": "500", "Authorization": "secret"}
    dev = Settings(_env_file=None, environment="dev")  # type: ignore[call-arg]
    prod = Settings(_env_file=None, environment="prod")  # type: ignore[call-arg]
    assert chaos_headers(incoming, dev) == {"X-Mock-Fail-Times": "2", "X-Mock-Delay-Ms": "500"}
    assert chaos_headers(incoming, prod) == {}
