"""Lab 5.1: unit and API tests, pytest-style.

You write the test bodies (and the `api_client` fixture in conftest.py). Each test shows
one pytest idea you know from xUnit or NUnit:

- @pytest.mark.parametrize is [Theory] + [InlineData]: one test, many rows.
- A fixture is a constructor-injected test dependency (`settings`, `api_client`).
- app.dependency_overrides is WebApplicationFactory's ConfigureTestServices.
- respx replaces the C# ACL at the HTTP level, so the real AclClient code runs.

Run only this lab: make lab N=1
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

pytestmark = pytest.mark.lab5_1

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
    # TODO(lab5.1): Fill in the priority table: (severity, symptoms, expected priority).
    # One row per rule of compute_priority in app/services/triage.py (BASE_PRIORITY,
    # DANGER_WORDS): each severity maps to P1-P4; "smoke", "burning" or
    # "sparking" moves it up one level; never above P1; the words match in any case.
    # Give each row an id: pytest.param("low", ["Fan noisy"], "P4", id="low-is-p4").
    pytest.param("low", ["Fan noisy"], "P4", id="todo-add-rows"),
]


@pytest.mark.parametrize(("severity", "symptoms", "expected"), PRIORITY_CASES)
def test_compute_priority_table(severity: str, symptoms: list[str], expected: str) -> None:
    # TODO(lab5.1): Check compute_priority for each row.
    # Turn the strings into enums (Severity(severity), Priority(expected)), call
    # compute_priority, and put the inputs in the assert message so a red row explains itself.
    raise NotImplementedError("TODO(lab5.1): Check compute_priority for each row.")


# ---- 2. Validation errors keep the ProblemDetails shape the C# client parses ----


def test_validation_error_has_the_problem_details_shape(api_client: ApiClient) -> None:
    # TODO(lab5.1): Check the whole ProblemDetails shape.
    # 1. client = api_client(); send valid_inspection(siteId="SITE-42", severity="urgent")
    #    with the header X-Correlation-ID: lab51-trace.
    # 2. Check: status 422, content type application/problem+json, the keys type, title,
    #    status, detail, instance, correlationId and errors, the correlation id echoed,
    #    and the errors list naming exactly the fields siteId and severity.
    raise NotImplementedError("TODO(lab5.1): Check the whole ProblemDetails shape.")


# ---- 3. An endpoint test with an overridden dependency (a recording fake ACL) ----


def test_create_inspection_sends_one_work_order_to_the_acl(api_client: ApiClient) -> None:
    # TODO(lab5.1): Check what the endpoint sent the fake ACL.
    # A FakeAclClient records every call in acl.calls (a 'spy' in .NET mocking terms).
    # 1. acl = FakeAclClient(); client = api_client(acl=acl).
    # 2. POST a valid inspection with severity "medium", symptoms ["Burning smell"] and the
    #    headers Idempotency-Key: lab51-key and X-Correlation-ID: lab51-trace.
    # 3. Check the 201 body (priority P2, workOrderId starts with "WO-"), then acl.calls:
    #    exactly one call, with the same key, correlation id, site, serial and priority.
    raise NotImplementedError("TODO(lab5.1): Check what the endpoint sent the fake ACL.")


# ---- 4. respx: the real AclClient against a pretend C# service ----


@respx.mock
async def test_acl_client_retries_a_timeout_then_succeeds() -> None:
    # TODO(lab5.1): Retry after a timeout, then succeed.
    # 1. route = respx.post(f"{ACL_BASE_URL}{WORK_ORDERS_PATH}").mock(side_effect=[
    #    httpx.ConnectTimeout("slow"), httpx.Response(201, json=WORK_ORDER_JSON)]).
    # 2. Use AclClient(ACL_BASE_URL, max_attempts=3, backoff_seconds=0) in `async with`.
    # 3. Check the work order id, route.call_count == 2, and that both attempts sent the
    #    same Idempotency-Key and a camelCase JSON body.
    raise NotImplementedError("TODO(lab5.1): Retry after a timeout, then succeed.")
