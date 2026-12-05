"""Lab 1.3: inspection intake API (models, triage rules and POST /api/v1/inspections).

These tests use the fake ACL (see the `app` fixture in conftest.py) and only check
status codes for errors, so they don't depend on the Lab 1.4 error handlers.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.models.inspection import (
    InspectionRequest,
    Priority,
    Severity,
    clean_symptoms,
    ensure_not_in_future,
)
from app.services.triage import compute_priority, make_inspection_id
from tests.fakes import FakeAclClient, valid_inspection

pytestmark = pytest.mark.lab1_3

URL = "/api/v1/inspections"


# ---- Triage rules (app/services/triage.py) ----


def test_compute_priority_maps_each_severity() -> None:
    expected = {
        Severity.CRITICAL: Priority.P1,
        Severity.HIGH: Priority.P2,
        Severity.MEDIUM: Priority.P3,
        Severity.LOW: Priority.P4,
    }
    for severity, priority in expected.items():
        got = compute_priority(severity, ["PA fan alarm"])
        assert got == priority, f"{severity} should map to {priority}, got {got}"


def test_compute_priority_moves_up_one_level_for_danger_words() -> None:
    assert compute_priority(Severity.MEDIUM, ["Burning smell near PSU"]) == Priority.P2
    assert compute_priority(Severity.LOW, ["light SMOKE from fan"]) == Priority.P3, (
        "The check must ignore case"
    )
    assert compute_priority(Severity.HIGH, ["Sparking at the connector"]) == Priority.P1


def test_compute_priority_never_goes_above_p1() -> None:
    assert compute_priority(Severity.CRITICAL, ["smoke", "burning"]) == Priority.P1


def test_make_inspection_id_is_stable_with_a_key_and_random_without() -> None:
    first = make_inspection_id("key-123")
    assert first == make_inspection_id("key-123"), "The same key must give the same id (uuid5)"
    assert first != make_inspection_id("key-456"), "Different keys must give different ids"
    assert first.version == 5, "Use uuid.uuid5(INSPECTION_ID_NAMESPACE, key)"
    random_id = make_inspection_id(None)
    assert random_id.version == 4, "Without a key, use uuid.uuid4()"
    assert random_id != make_inspection_id(None)


# ---- Model validators (app/models/inspection.py) ----


def test_clean_symptoms_trims_squeezes_and_drops_repeats() -> None:
    raw = ["  PA fan alarm ", "pa  FAN alarm", "Tx   power low"]
    assert clean_symptoms(raw) == ["PA fan alarm", "Tx power low"], (
        "Expected trimmed text, single spaces, and the first of each repeat (ignoring case)"
    )


def test_ensure_not_in_future_accepts_past_and_rejects_future() -> None:
    now = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
    past = now - timedelta(hours=1)
    assert ensure_not_in_future(past, now=now) == past, "A past time is returned unchanged"
    with pytest.raises(ValueError):
        ensure_not_in_future(now + timedelta(days=1), now=now)


def test_request_model_cleans_symptoms() -> None:
    raw = ["  PA fan alarm ", "pa fan alarm", "Tx power low"]
    expected = clean_symptoms(raw)  # your helper runs first
    request = InspectionRequest.model_validate(valid_inspection(symptoms=raw))
    assert request.symptoms == expected, (
        "InspectionRequest kept the raw symptoms. Return clean_symptoms(value) in the validator"
    )


def test_request_model_rejects_future_observed_at() -> None:
    future = datetime.now(UTC) + timedelta(days=1)
    with pytest.raises(ValueError):
        ensure_not_in_future(future)  # your helper runs first
    body = valid_inspection(observedAt=future.isoformat())
    with pytest.raises(ValidationError, match="observedAt"):
        InspectionRequest.model_validate(body)


def test_request_model_rejects_bad_fields() -> None:
    body = valid_inspection(siteId="site-42", severity="urgent", symptoms=[])
    with pytest.raises(ValidationError) as info:
        InspectionRequest.model_validate(body)
    failed = {err["loc"][0] for err in info.value.errors()}
    assert {"siteId", "severity", "symptoms"} <= failed


# ---- The endpoint (app/api/inspections.py) ----


def test_post_valid_inspection_returns_201(client: TestClient, fake_acl: FakeAclClient) -> None:
    response = client.post(URL, json=valid_inspection())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "registered"
    assert body["priority"] == "P2", "severity 'high' should give priority P2"
    assert body["workOrderId"].startswith("WO-"), "Use the work order id from the ACL"
    assert uuid.UUID(body["inspectionId"])
    assert body["correlationId"], "Include the correlation id (from Depends(get_correlation_id))"
    assert body["receivedAt"].endswith("Z"), "receivedAt must be UTC, e.g. datetime.now(UTC)"
    assert len(fake_acl.calls) == 1, "Call acl.create_work_order exactly once"


def test_post_sends_the_right_work_order_to_the_acl(
    client: TestClient, fake_acl: FakeAclClient
) -> None:
    body = valid_inspection(severity="medium", symptoms=["Burning smell near PSU"])
    response = client.post(URL, json=body, headers={"Idempotency-Key": "abc-123"})
    assert response.status_code == 201, response.text
    call = fake_acl.calls[0]
    assert call.request.site_id == "SITE-0042"
    assert call.request.equipment_serial == "NW-7Q2K9P4M"
    assert call.request.priority == Priority.P2, "medium + 'burning' should be bumped to P2"
    assert call.idempotency_key == "abc-123", "Pass the client's Idempotency-Key to the ACL"
    assert str(call.request.inspection_id) == response.json()["inspectionId"]


def test_post_with_same_idempotency_key_gives_same_ids(client: TestClient) -> None:
    headers = {"Idempotency-Key": "retry-me-42"}
    first = client.post(URL, json=valid_inspection(), headers=headers).json()
    second = client.post(URL, json=valid_inspection(), headers=headers).json()
    assert first["inspectionId"] == second["inspectionId"], "Same key -> same inspectionId"
    assert first["workOrderId"] == second["workOrderId"], "Same key -> same work order"


def test_post_invalid_inspection_returns_422(client: TestClient) -> None:
    body = valid_inspection(equipment={"model": "RX-999", "serialNumber": "123"})
    response = client.post(URL, json=body)
    assert response.status_code == 422, "FastAPI should reject invalid bodies with 422"


def test_invalid_inspection_never_reaches_the_acl(
    client: TestClient, fake_acl: FakeAclClient
) -> None:
    # The same mistakes as data/samples/inspection-invalid.json.
    body = valid_inspection(siteId="site-42", severity="urgent", symptoms=[], technicianName="x")
    body["equipment"] = {"model": "RX-999", "serialNumber": "7Q2K9P4M", "firmwareVersion": "4.2"}
    body["observedAt"] = "2026-11-20T08:15:00"  # no time zone
    response = client.post(URL, json=body)
    assert response.status_code == 422
    assert fake_acl.calls == [], "Invalid input must be rejected before anything calls the C# ACL"


def test_post_unknown_site_returns_422(client: TestClient) -> None:
    response = client.post(URL, json=valid_inspection(siteId="SITE-9999"))
    assert response.status_code == 422, (
        "The fake ACL raises UnknownSiteError for SITE-9999. Let it bubble up (don't catch it)"
    )
