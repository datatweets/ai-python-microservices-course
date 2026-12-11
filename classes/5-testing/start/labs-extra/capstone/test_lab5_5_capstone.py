"""Capstone (Lab 5.5): verify one visible rack connection, with three photos.

The feature, POST /api/v1/inspections/{id}/verify-connection, is given and complete. It
puts Classes 1-4 together: the upload checks (Class 1), the image preparation and the
vision model (Class 4), and a cited answer (Class 3). The model only says what it SEES at
each cable end. Plain Python compares that with the approved wiring spec in data/wiring.

You prove it the way a field team would rehearse it, with three photos:
    rack-01  correct port   -> match
    rack-03  wrong port     -> possible_mismatch (TX and RX swapped)
    rack-06  blurry photo   -> need_clearer_photo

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


def post_photo(client: TestClient, photo: Path, model: str, port: str) -> dict:
    """Given: upload one photo with the model and the port to check (multipart form)."""
    response = client.post(
        URL,
        files={"file": (photo.name, photo.read_bytes(), "image/png")},
        data={"model": model, "port": port},
    )
    return {"status": response.status_code, **response.json()}


@pytest.mark.parametrize(
    ("photo", "model", "port", "verdict", "observed", "citation"),
    [
        ("rack-01-rx200-ok.png", "RX-200", "TX OUT", "match", "TX IN", "rx-200-wiring-v3.1#tx-out"),
        (
            "rack-03-rx200-txrx-swapped.png",
            "RX-200",
            "TX OUT",
            "possible_mismatch",
            "RX OUT",
            "rx-200-wiring-v3.1#tx-out",
        ),
        (
            "rack-06-px50-blurry.png",
            "PX-50",
            "RF OUT",
            "need_clearer_photo",
            None,
            "px-50-wiring-v1.4#rf-out",
        ),
    ],
    ids=["rack-01-match", "rack-03-mismatch", "rack-06-blurry"],
)
def test_one_connection_three_photos(
    client: TestClient,
    course_data_dir: Path,
    photo: str,
    model: str,
    port: str,
    verdict: str,
    observed: str | None,
    citation: str,
) -> None:
    # TODO(lab5.5): Check one port in each of the three rehearsal photos.
    # The photo is course_data_dir / "images" / photo. Send it with post_photo(...), then
    # assert: status 200; the expected verdict; "observed" (what the photo shows at the far
    # end of the cable); the citation's "id"; and provider "recorded" (a replayed Gemini
    # answer, not the fake). Put the whole body in each assert message: when a check
    # fails, you see what the API said.
    raise NotImplementedError("TODO(lab5.5): Check one port in each of the three rehearsal photos.")


def test_no_spec_means_no_guess_and_no_model_call(
    app: FastAPI, client: TestClient, course_data_dir: Path
) -> None:
    # TODO(lab5.5): No wiring spec: a 422, and the model is never called.
    # There is no data/wiring spec for the RX-300. Swap in a counting fake:
    # fake = FakePortModel({}) and app.dependency_overrides[get_port_model] = lambda: fake.
    # Post rack-01 as an "RX-300", port "TX OUT". Assert: status 422, the problem "type"
    # ends with "/no-wiring-spec", and fake.calls == 0 (the cheap check runs before the
    # paid one).
    raise NotImplementedError("TODO(lab5.5): No wiring spec: a 422, and the model is never called.")


# ---- Given: a known model miss, kept visible with xfail ----


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="rack-01 J7 FAN: the recorded model reports the seated fan plug as an empty socket",
)
def test_fan_plug_on_rack_01_is_a_known_model_miss(
    client: TestClient, course_data_dir: Path
) -> None:
    """The fan plug on these drawings fools the model (Lab 5.3's rack-03 story, again).
    The answer is "possible_mismatch", never a wrong "match": a mistake on the safe side."""
    body = post_photo(
        client, course_data_dir / "images" / "rack-01-rx200-ok.png", "RX-200", "J7 FAN"
    )
    assert body["verdict"] == "match", body
