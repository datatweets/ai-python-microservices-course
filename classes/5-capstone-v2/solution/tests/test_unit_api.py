"""Given: unit and API tests, pytest-style.

You write the test bodies (and the `api_client` fixture in conftest.py). Each test shows
one pytest idea you know from xUnit or NUnit:

- @pytest.mark.parametrize is [Theory] + [InlineData]: one test, many rows.
- A fixture is a constructor-injected test dependency (`settings`, `api_client`).
- app.dependency_overrides is WebApplicationFactory's ConfigureTestServices.
- respx replaces the C# ACL at the HTTP level, so the real AclClient code runs.

Run only this file: uv run pytest tests/test_unit_api.py
"""

from __future__ import annotations

import json  # noqa: F401 (used in a TODO)
from collections.abc import Callable

import httpx  # noqa: F401 (used in a TODO)
import pytest
import respx  # noqa: F401 (used in a TODO)
from fastapi.testclient import TestClient

from app.models.inspection import (  # noqa: F401 (used in a TODO)
    Priority,
    Severity,
    WorkOrderCreate,
)
from app.services.acl_client import WORK_ORDERS_PATH, AclClient  # noqa: F401 (used in a TODO)
from app.services.triage import compute_priority  # noqa: F401 (used in a TODO)
from tests.fakes import FakeAclClient, valid_inspection  # noqa: F401 (used in a TODO)

# The type of the `api_client` fixture: a function that returns a TestClient.
ApiClient = Callable[..., TestClient]

URL = "/api/v1/inspections"
ACL_BASE_URL = "http://acl.test"
WORK_ORDER_JSON = {
    "workOrderId": "WO-000777",
    "status": "open",
    "createdAt": "2026-11-20T08:16:00Z",
}


# ---- 1. A parametrized table (xUnit: [Theory] with [InlineData] rows) ----

PRIORITY_CASES = [
    pytest.param("critical", ["Fan alarm"], "P1", id="critical-is-p1"),
    pytest.param("high", ["Fan alarm"], "P2", id="high-is-p2"),
    pytest.param("medium", ["Fan alarm"], "P3", id="medium-is-p3"),
    pytest.param("low", ["Fan noisy"], "P4", id="low-is-p4"),
    pytest.param("medium", ["Smoke from the PA module"], "P2", id="smoke-moves-up"),
    pytest.param("low", ["Burning smell near PSU"], "P3", id="burning-moves-up"),
    pytest.param("high", ["SPARKING at the feeder"], "P1", id="any-case-moves-up"),
    pytest.param("critical", ["Smoke and sparking"], "P1", id="never-above-p1"),
    pytest.param("medium", ["Smokey cabinet door", "Tx power low"], "P2", id="substring"),
]


@pytest.mark.parametrize(("severity", "symptoms", "expected"), PRIORITY_CASES)
def test_compute_priority_table(severity: str, symptoms: list[str], expected: str) -> None:
    actual = compute_priority(Severity(severity), symptoms)
    assert actual == Priority(expected), f"{severity} + {symptoms} gave {actual}, not {expected}"


# ---- 2. Validation errors keep the ProblemDetails shape the C# client parses ----


def test_validation_error_has_the_problem_details_shape(api_client: ApiClient) -> None:
    client = api_client()
    body = valid_inspection(siteId="SITE-42", severity="urgent")
    response = client.post(URL, json=body, headers={"X-Correlation-ID": "lab51-trace"})
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    problem = response.json()
    expected_keys = {"type", "title", "status", "detail", "instance", "correlationId", "errors"}
    assert expected_keys <= set(problem), f"Missing keys: {expected_keys - set(problem)}"
    assert problem["type"] == "https://fielddx.example/problems/validation-error"
    assert problem["status"] == 422 and problem["instance"] == URL
    assert problem["correlationId"] == "lab51-trace" == response.headers["X-Correlation-ID"]
    assert {error["field"] for error in problem["errors"]} == {"siteId", "severity"}
    assert all(error["message"] for error in problem["errors"]), "Every error needs a message"


# ---- 3. An endpoint test with an overridden dependency (a recording fake ACL) ----


def test_create_inspection_sends_one_work_order_to_the_acl(api_client: ApiClient) -> None:
    acl = FakeAclClient()
    client = api_client(acl=acl)
    body = valid_inspection(severity="medium", symptoms=["Burning smell"])
    headers = {"Idempotency-Key": "lab51-key", "X-Correlation-ID": "lab51-trace"}
    response = client.post(URL, json=body, headers=headers)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["priority"] == "P2" and created["workOrderId"].startswith("WO-")
    assert len(acl.calls) == 1, f"Expected one ACL call, got {len(acl.calls)}"
    call = acl.calls[0]
    assert call.idempotency_key == "lab51-key" and call.correlation_id == "lab51-trace"
    assert call.request.site_id == "SITE-0042"
    assert call.request.equipment_serial == "524TQK0042"
    assert call.request.priority == Priority.P2
    assert str(call.request.inspection_id) == created["inspectionId"]


# ---- 4. respx: the real AclClient against a pretend C# service ----


@respx.mock
async def test_acl_client_retries_a_timeout_then_succeeds() -> None:
    route = respx.post(f"{ACL_BASE_URL}{WORK_ORDERS_PATH}").mock(
        side_effect=[httpx.ConnectTimeout("slow"), httpx.Response(201, json=WORK_ORDER_JSON)]
    )
    request = WorkOrderCreate.model_validate(
        {
            "inspectionId": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "siteId": "SITE-0042",
            "equipmentSerial": "524TQK0042",
            "priority": "P2",
            "summary": "SLR5500: Fan alarm",
        }
    )
    async with AclClient(ACL_BASE_URL, max_attempts=3, backoff_seconds=0) as client:
        work_order = await client.create_work_order(
            request, correlation_id="lab51-trace", idempotency_key="lab51-key"
        )
    assert work_order.work_order_id == "WO-000777"
    assert route.call_count == 2, (
        f"One timeout, one retry: expected 2 calls, saw {route.call_count}"
    )
    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert keys == {"lab51-key"}, "A retry must reuse the same Idempotency-Key"
    assert "equipmentSerial" in json.loads(route.calls.last.request.content)
