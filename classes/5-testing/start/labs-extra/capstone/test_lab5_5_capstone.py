"""Capstone (Lab 5.5): verify one visible rack connection, with three photos.

The feature, POST /api/v1/inspections/{id}/verify-connection, is given and complete. It
puts Days 1-4 together: the upload checks (Day 1), the image preparation and the
vision model (Day 4), and a cited answer (Day 3). The model only says what it SEES at
each cable end. Plain Python compares that with the approved wiring spec in data/wiring.

You prove it the way a field team would rehearse it, with three photos of an SLR 5500's
rear panel, checking its Rx jack:
    rack-01  receive coax on Rx      -> match
    rack-03  Rx jack empty           -> possible_mismatch
    rack-04  blurry photo            -> need_clearer_photo

The tests replay REAL Gemini observations (recorded mode, data/recordings/ports): free,
and the same on every run.

Your starter ships this file in labs-extra/capstone/, outside tests/, so its unfinished
tests can't turn Lab 5.4's pipeline red. Copy it in when the capstone starts:
    cp labs-extra/capstone/test_lab5_5_capstone.py tests/
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.services.connections import FakePortModel, get_port_model  # noqa: F401 (TODO)

pytestmark = pytest.mark.lab5_5

URL = "/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/verify-connection"


def post_photo(client: TestClient, photo: Path, port: str, model: str = "SLR5500") -> dict:
    """Given: upload one photo with the model and the port to check (multipart form)."""
    response = client.post(
        URL,
        files={"file": (photo.name, photo.read_bytes(), "image/jpeg")},
        data={"model": model, "port": port},
    )
    return {"status": response.status_code, **response.json()}


@pytest.mark.parametrize(
    ("photo", "port", "verdict", "observed", "citation"),
    [
        ("rack-01-slr5500-ok.jpg", "Rx", "match", "cable", "slr5500-wiring-v1.0#rx"),
        (
            "rack-03-slr5500-rx-empty.jpg",
            "Rx",
            "possible_mismatch",
            "nothing",
            "slr5500-wiring-v1.0#rx",
        ),
        ("rack-04-slr5500-blurry.jpg", "Rx", "need_clearer_photo", None, "slr5500-wiring-v1.0#rx"),
    ],
    ids=["rack-01-match", "rack-03-mismatch", "rack-04-blurry"],
)
def test_one_connection_three_photos(
    client: TestClient,
    course_data_dir: Path,
    photo: str,
    port: str,
    verdict: str,
    observed: str | None,
    citation: str,
) -> None:
    # TODO(lab5.5): Check one port in each of the three rehearsal photos.
    # The photo is course_data_dir / "images" / photo. Send it with post_photo(...), then
    # assert: status 200; the expected verdict; "observed" (what the photo shows at the
    # port: "cable" or "nothing"); the citation's "id"; and provider "recorded" (a replayed
    # Gemini answer, not the fake). Put the whole body in each assert message: when a
    # check fails, you see what the API said.
    raise NotImplementedError("TODO(lab5.5): Check one port in each of the three rehearsal photos.")


def test_no_rule_means_no_guess_and_no_model_call(
    app: FastAPI, client: TestClient, course_data_dir: Path
) -> None:
    # TODO(lab5.5): No rule for the port: a 422, and the model is never called.
    # The SLR 5500 spec has no rule for the USB port. Swap in a counting fake:
    # fake = FakePortModel({}) and app.dependency_overrides[get_port_model] = lambda: fake.
    # Post rack-01 with port "USB". Assert: status 422, the problem "type" ends with
    # "/unknown-port", and fake.calls == 0 (the cheap check runs before the paid one).
    raise NotImplementedError(
        "TODO(lab5.5): No rule for the port: a 422, and the model is never called."
    )


# ---- Given: one photo, two findings ----


def test_the_coax_on_ref_shows_up_on_both_jacks(client: TestClient, course_data_dir: Path) -> None:
    """rack-02: the receive coax is on REF. Rx is empty (it needs a cable) and REF has a
    cable (it must stay empty): two mismatches from one mistake, each cited to its own row."""
    photo = course_data_dir / "images" / "rack-02-slr5500-rx-on-ref.jpg"
    rx, ref = post_photo(client, photo, "Rx"), post_photo(client, photo, "REF")
    assert (rx["verdict"], rx["observed"]) == ("possible_mismatch", "nothing"), rx
    assert (ref["verdict"], ref["observed"]) == ("possible_mismatch", "cable"), ref
    assert ref["citation"]["id"] == "slr5500-wiring-v1.0#ref", ref
