"""Integration tests against the real mock C# ACL (mock-acl/ in the course repo).

Start it first:  make acl-up   (or: cd mock-acl && dotnet run --urls http://localhost:8080)
Run:             uv run pytest -m integration
They skip themselves when the mock ACL can't be reached.
"""

from __future__ import annotations

import os
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.errors import UnknownSiteError, UpstreamUnavailableError
from app.main import create_app
from app.models.inspection import Priority, WorkOrderCreate
from app.services.acl_client import AclClient
from tests.fakes import valid_inspection

pytestmark = pytest.mark.integration

ACL_BASE_URL = os.environ.get("FIELDASSIST_ACL_BASE_URL", "http://localhost:8080")


@pytest.fixture(scope="module", autouse=True)
def require_mock_acl() -> None:
    """Skip every test in this file if the mock ACL isn't running."""
    try:
        httpx.get(f"{ACL_BASE_URL}/acl/v1/health", timeout=1.0).raise_for_status()
    except httpx.HTTPError:
        pytest.skip(f"Mock ACL not reachable at {ACL_BASE_URL}. Start it with `make acl-up`.")


def work_order(site_id: str = "SITE-0042") -> WorkOrderCreate:
    """A work-order body with a fresh inspection id."""
    return WorkOrderCreate(
        inspection_id=uuid.uuid4(),
        site_id=site_id,
        equipment_serial="NW-7Q2K9P4M",
        priority=Priority.P2,
        summary="RX-200 NW-7Q2K9P4M: PA fan alarm",
    )


def client(**kwargs: object) -> AclClient:
    """A real client pointed at the mock, with a short backoff."""
    return AclClient(ACL_BASE_URL, backoff_seconds=0.05, **kwargs)  # type: ignore[arg-type]


async def test_same_idempotency_key_returns_same_work_order() -> None:
    key = f"it-{uuid.uuid4()}"
    body = work_order()
    async with client() as acl:
        first = await acl.create_work_order(body, correlation_id="it-1", idempotency_key=key)
        second = await acl.create_work_order(body, correlation_id="it-1", idempotency_key=key)
    assert first.work_order_id.startswith("WO-")
    assert second.work_order_id == first.work_order_id


async def test_unknown_site_raises_unknown_site_error() -> None:
    async with client() as acl:
        with pytest.raises(UnknownSiteError):
            await acl.create_work_order(
                work_order("SITE-9999"), correlation_id="it-2", idempotency_key=f"it-{uuid.uuid4()}"
            )


async def test_retries_through_two_mock_failures() -> None:
    async with client(max_attempts=3, extra_headers={"X-Mock-Fail-Times": "2"}) as acl:
        result = await acl.create_work_order(
            work_order(), correlation_id="it-3", idempotency_key=f"it-{uuid.uuid4()}"
        )
    assert result.status == "open"


async def test_slow_acl_gives_upstream_unavailable() -> None:
    slow = {"X-Mock-Delay-Ms": "800"}
    async with client(max_attempts=2, timeout_seconds=0.2, extra_headers=slow) as acl:
        with pytest.raises(UpstreamUnavailableError):
            await acl.create_work_order(
                work_order(), correlation_id="it-4", idempotency_key=f"it-{uuid.uuid4()}"
            )


def test_full_api_call_in_http_mode() -> None:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, environment="dev", acl_mode="http", acl_base_url=ACL_BASE_URL
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as api:
        ready = api.get("/health/ready")
        response = api.post(
            "/api/v1/inspections",
            json=valid_inspection(),
            headers={"X-Correlation-ID": "it-full-1", "X-Mock-Fail-Times": "1"},
        )
    assert ready.json()["checks"]["acl"] == "ok", "The database check may fail if it isn't running"
    assert response.status_code == 201, response.text
    assert response.json()["workOrderId"].startswith("WO-")
    assert response.json()["correlationId"] == "it-full-1"
