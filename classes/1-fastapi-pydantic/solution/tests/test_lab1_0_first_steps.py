"""Lab 1.0: first steps with Pydantic and FastAPI (basics/models.py, basics/api.py).

Each test fails with the TODO of the step it checks, so a red line tells you what's next.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from basics import api
from basics.models import Site

pytestmark = pytest.mark.lab1_0

GOOD: dict[str, Any] = {
    "site_id": "SITE-0500",
    "name": "Lake Side",
    "region": "west",
    "mast_height_m": 30,
}
FIELDS = ("site_id", "name", "region", "mast_height_m", "online", "notes")

TODO_FIELDS = "TODO(lab1.0): Step 1.0.1: give Site its six fields"
TODO_RULES = "TODO(lab1.0): Step 1.0.3: add the rules"
TODO_TIDY = "TODO(lab1.0): Step 1.0.4: tidy the name"
TODO_HEALTH = "TODO(lab1.0): Step 1.0.6: GET /health"
TODO_GET = "TODO(lab1.0): Step 1.0.8: GET /sites/{site_id}"
TODO_LIST = "TODO(lab1.0): Step 1.0.9: GET /sites"
TODO_CREATE = "TODO(lab1.0): Step 1.0.10: POST /sites"
TODO_STORE = "TODO(lab1.0): Step 1.0.11: use Depends(get_store)"


def need_fields() -> None:
    missing = [name for name in FIELDS if name not in Site.model_fields]
    if missing:
        pytest.fail(f"{TODO_FIELDS}\nMissing: {', '.join(missing)}")


def expect(ok: bool, todo: str, detail: str) -> None:
    if not ok:
        pytest.fail(f"{todo}\n{detail}")


@pytest.fixture
def client() -> Iterator[TestClient]:
    """A client for the small app. The store is put back as it was after each test."""
    saved = dict(api.SITES)
    yield TestClient(api.app)
    api.SITES.clear()
    api.SITES.update(saved)
    api.app.dependency_overrides.clear()


# ---- Part 1: Pydantic on its own ----


def test_site_fields_and_defaults() -> None:
    need_fields()
    site = Site(**GOOD).model_dump()
    assert site["online"] is True, "online should default to True"
    assert site["notes"] is None, "notes should default to None"
    assert Site(**GOOD | {"mast_height_m": "30"}).model_dump()["mast_height_m"] == 30, (
        "mast_height_m is an int: Pydantic turns the text '30' into 30"
    )


def test_site_fields_required() -> None:
    need_fields()
    with pytest.raises(ValidationError):
        Site.model_validate({"site_id": "SITE-0500", "region": "west", "mast_height_m": 30})


@pytest.mark.parametrize(
    ("field", "bad"),
    [("site_id", "site-42"), ("region", "middle"), ("mast_height_m", 0), ("mast_height_m", 400)],
)
def test_site_rules_reject_bad_values(field: str, bad: object) -> None:
    need_fields()
    try:
        Site(**GOOD | {field: bad})
    except ValidationError as exc:
        assert exc.errors()[0]["loc"] == (field,), "The error should point at the bad field"
        return
    pytest.fail(f"{TODO_RULES}\nSite accepted {field}={bad!r}")


def test_tidy_name() -> None:
    need_fields()
    name = Site(**GOOD | {"name": "  lake   SIDE "}).model_dump()["name"]
    expect(name == "Lake Side", TODO_TIDY, f"Expected 'Lake Side', got {name!r}")


# ---- Part 2: FastAPI step by step ----


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    expect(response.status_code == 200, TODO_HEALTH, f"Got {response.status_code}")
    assert response.json() == {"status": "ok"}


def test_get_site_found(client: TestClient) -> None:
    response = client.get("/sites/SITE-0042")
    expect(response.status_code == 200, TODO_GET, f"Got {response.status_code}")
    assert response.json()["name"] == "Hilltop North"


def test_get_site_unknown_is_404(client: TestClient) -> None:
    response = client.get("/sites/SITE-9999")
    expect(
        response.json() == {"detail": "Site SITE-9999 not found"},
        TODO_GET,
        f"An unknown site should be a 404 with detail 'Site SITE-9999 not found', "
        f"got {response.status_code} {response.json()}",
    )
    assert response.status_code == 404


def test_list_sites_filters_by_region(client: TestClient) -> None:
    response = client.get("/sites", params={"region": "north"})
    expect(response.status_code == 200, TODO_LIST, f"Got {response.status_code}")
    ids = [site["site_id"] for site in response.json()]
    assert ids == ["SITE-0042", "SITE-0213"], "?region=north gives the two northern sites"


def test_list_sites_limit(client: TestClient) -> None:
    response = client.get("/sites")
    expect(response.status_code == 200, TODO_LIST, f"Got {response.status_code}")
    assert len(response.json()) == 4, "With no filter you get every site"
    assert len(client.get("/sites", params={"limit": 1}).json()) == 1, "?limit=1 gives one"


def test_create_site_returns_201(client: TestClient) -> None:
    need_fields()
    response = client.post("/sites", json=GOOD)
    expect(response.status_code == 201, TODO_CREATE, f"Got {response.status_code}")
    assert response.json()["name"] == "Lake Side"
    assert client.get("/sites/SITE-0500").status_code == 200, "The new site can be read back"


def test_create_site_twice_is_409(client: TestClient) -> None:
    need_fields()
    response = client.post("/sites", json=GOOD | {"site_id": "SITE-0042"})
    expect(
        response.status_code == 409,
        TODO_CREATE,
        f"A taken id should be a 409, got {response.status_code}",
    )
    assert response.json() == {"detail": "Site SITE-0042 already exists"}


def test_create_site_bad_body_is_422(client: TestClient) -> None:
    need_fields()
    response = client.post("/sites", json=GOOD | {"mast_height_m": "tall"})
    expect(response.status_code == 422, TODO_CREATE, f"Got {response.status_code}")
    assert response.json()["detail"][0]["loc"] == ["body", "mast_height_m"]


def test_endpoints_use_the_store(client: TestClient) -> None:
    api.app.dependency_overrides[api.get_store] = lambda: {}
    response = client.get("/sites")
    expect(
        response.status_code == 200 and response.json() == [],
        TODO_STORE,
        "With an empty store swapped in, GET /sites should give []. "
        "Does list_sites still read SITES directly?",
    )
    assert client.get("/sites/SITE-0042").status_code == 404, "get_site should use the store too"
