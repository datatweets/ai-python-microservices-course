"""Given: contract tests for the C# ACL bridge.

The C# team generates its client from our OpenAPI document (NSwag). If a field is renamed
or a type changes, their build breaks, or worse, their code reads null at run time. A
**snapshot test** keeps a reviewed copy of the contract in git
(contracts/openapi.snapshot.json) and fails on ANY change, so a contract change is
always a decision, made in a pull request, never an accident.

Changed the API on purpose? Update the snapshot, then review the diff in git:
    make snapshot
    (or: uv run pytest tests/test_contracts.py --update-snapshot)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.fakes import FakeAclClient, valid_inspection  # noqa: F401 (used in a TODO)

SNAPSHOT = Path(__file__).resolve().parent.parent / "contracts" / "openapi.snapshot.json"
URL = "/api/v1/inspections"


# ---- Given: a readable diff, so a failure says WHAT changed ----


def contract_differences(old: Any, new: Any, path: str = "$") -> list[str]:
    """Every place where two JSON documents differ, as 'path: old -> new' lines."""
    if isinstance(old, dict) and isinstance(new, dict):
        lines = []
        for key in sorted(set(old) | set(new)):
            where = f"{path}.{key}"
            if key not in new:
                lines.append(f"{where}: removed")
            elif key not in old:
                lines.append(f"{where}: added")
            else:
                lines.extend(contract_differences(old[key], new[key], where))
        return lines
    if old != new:
        return [f"{path}: {json.dumps(old)[:60]} -> {json.dumps(new)[:60]}"]
    return []


def current_contract() -> dict[str, Any]:
    """The OpenAPI document exactly as /openapi.json serves it (generator-friendly)."""
    return create_app().openapi()


def write_snapshot(document: dict[str, Any]) -> None:
    """Save the contract like `make openapi` does: pretty-printed, in the same order as /docs."""
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


# ---- Your tests ----


def test_openapi_matches_the_reviewed_snapshot(update_snapshot: bool) -> None:
    current = current_contract()
    if update_snapshot:
        write_snapshot(current)
        pytest.skip(f"Snapshot updated: {SNAPSHOT.name}. Review the git diff before you commit.")
    assert SNAPSHOT.exists(), f"No snapshot yet. Create it with: make snapshot ({SNAPSHOT})"
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    changes = contract_differences(snapshot, current)
    assert not changes, (
        f"The API contract changed in {len(changes)} places (the C# client depends on it):\n  "
        + "\n  ".join(changes[:20])
        + "\nIf this change is on purpose, run `make snapshot` and commit the new file."
    )


def test_the_contract_keeps_what_the_csharp_client_relies_on() -> None:
    contract = current_contract()
    operation = contract["paths"][URL]["post"]
    assert operation["operationId"] == "createInspection"
    request_schema = contract["components"]["schemas"]["InspectionRequest"]
    expected = {"siteId", "technicianId", "equipment", "symptoms", "severity", "observedAt"}
    assert set(request_schema["required"]) == expected
    assert '{"type": "null"}' not in json.dumps(contract), (
        "A nullable union is back: NSwag turns it into a wrapper class"
    )


INVALID_PAYLOADS = [
    pytest.param({"siteId": "SITE-42"}, id="bad-site-id"),
    pytest.param({"technicianId": "Dana Whitfield"}, id="a-name-not-an-id"),
    pytest.param({"severity": "urgent"}, id="unknown-severity"),
    pytest.param({"symptoms": []}, id="no-symptoms"),
    pytest.param({"observedAt": "2099-01-01T00:00:00Z"}, id="in-the-future"),
    pytest.param({"observedAt": "2026-11-20T08:15:00"}, id="no-timezone"),
    pytest.param({"priority": "P1"}, id="extra-field"),
]


@pytest.mark.parametrize("changes", INVALID_PAYLOADS)
def test_an_invalid_payload_never_reaches_the_acl(
    changes: dict[str, Any], client: TestClient, fake_acl: FakeAclClient
) -> None:
    response = client.post(URL, json=valid_inspection(**changes))
    assert response.status_code == 422, f"{changes} was accepted: {response.text[:200]}"
    assert response.json()["type"].endswith("/validation-error")
    assert fake_acl.calls == [], "An invalid payload must be stopped before the C# ACL is called"
