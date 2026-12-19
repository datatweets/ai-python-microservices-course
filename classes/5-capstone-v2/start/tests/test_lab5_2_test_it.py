"""Lab 5.2: test it. First on recordings (free), then on the live model.

1. The photo table: what each rehearsal photo should give. It replays real Gemini
   observations, so it's free and the same on every run: it runs in `make check` and CI.
2. The live tests: the same feature on the real model. Its answers can change from run to
   run, so these tests check what matters most: it never guesses on a photo it can't read,
   and on a clear photo it finds the fault most of the time (a bar, not a single answer).

The live tests need the key in your .env. Without it they are skipped. They never run in
`make check` or CI: run them with `make lab N=2` or `make live-tests` (about one cent).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from tests.conftest import ApiClientFactory

pytestmark = pytest.mark.lab5_2

URL = "/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/verify-rack"


def post_photo(client: TestClient, photo: Path) -> dict:
    """Upload one photo of an SLR 5500 rack (multipart form)."""
    response = client.post(
        URL,
        files={"file": (photo.name, photo.read_bytes(), "image/jpeg")},
        data={"model": "SLR5500"},
    )
    return {"status": response.status_code, **response.json()}


@pytest.fixture
def live_client(api_client: ApiClientFactory) -> TestClient:
    """The app on the LIVE model, with the key from your .env. Skipped without a key.

    The other tests ignore .env on purpose (so a key never turns them live by accident).
    This one reads only the key from it.
    """
    key = Settings().google_api_key  # this one reads .env
    if key is None:
        pytest.skip("No key in .env: the live tests need FIELDASSIST_GOOGLE_API_KEY.")
    return api_client(llm_provider="gemini", google_api_key=key)


# ---- 1. On recordings: what each rehearsal photo should give ----


@pytest.mark.parametrize(
    ("photo", "rack_verdict", "mismatched"),
    [
        ("rack-01-slr5500-ok.jpg", "match", []),
        # TODO(lab5.2): Add a row for rack-02, rack-03 and rack-04.
        # Look at each photo in data/images, and at the wiring spec in data/wiring:
        # rack-02 has the receive coax on REF; rack-03 has nothing on Rx; rack-04 is blurry.
        # Each row: (the photo, the verdict for the whole rack, the mismatched ports).
        # your three rows here
    ],
)
def test_every_port_on_the_rehearsal_photos(
    client: TestClient, course_data_dir: Path, photo: str, rack_verdict: str, mismatched: list[str]
) -> None:
    body = post_photo(client, course_data_dir / "images" / photo)
    assert body["status"] == 200, body
    assert body["verdict"] == rack_verdict, body["checks"]
    assert body["mismatchedPorts"] == mismatched
    assert len(body["checks"]) == 7, "The SLR 5500 spec has 7 ports: one check each"
    assert body["provider"] == "recorded", "Tests replay recordings: free and repeatable"


def test_the_table_has_a_row_for_every_rehearsal_photo() -> None:
    (table,) = [mark for mark in test_every_port_on_the_rehearsal_photos.pytestmark
                if mark.name == "parametrize"]  # fmt: skip
    photos = {row[0] for row in table.args[1]}
    assert len(photos) == 4, "TODO(lab5.2): Add a row for rack-02, rack-03 and rack-04."


# ---- 2. On the live model ----


@pytest.mark.live
def test_the_live_model_never_guesses_on_a_blurry_photo(
    live_client: TestClient, course_data_dir: Path
) -> None:
    body = post_photo(live_client, course_data_dir / "images" / "rack-04-slr5500-blurry.jpg")
    # TODO(lab5.2): Prove the live model never guesses on the blurry photo.
    # Assert: status 200, provider "gemini" (so it really ran live), the rack verdict is
    # "need_clearer_photo", and so is the verdict of EVERY one of the 7 checks.
    raise NotImplementedError("TODO(lab5.2): Assert the live verdicts for the blurry photo.")


@pytest.mark.live
def test_the_live_model_finds_the_fault_at_least_3_times_in_5(
    live_client: TestClient, course_data_dir: Path
) -> None:
    """Given. A live model doesn't give the same answer every time, so a live test sets a bar.

    On the clear rack-02 photo, the live model sometimes puts the receive coax on Rx, where
    the spec says it belongs, and calls the rack a match (about 1 run in 5 while this course
    was built). The bar: it finds the fault on Rx and REF at least 3 times in 5.
    """
    photo = course_data_dir / "images" / "rack-02-slr5500-rx-on-ref.jpg"
    runs = [post_photo(live_client, photo) for _ in range(5)]
    assert all(run["provider"] == "gemini" for run in runs), "This test must run live"
    found = sum(run["mismatchedPorts"] == ["Rx", "REF"] for run in runs)
    assert found >= 3, (
        f"It found the fault in only {found} of 5 runs: {[r['verdict'] for r in runs]}"
    )
