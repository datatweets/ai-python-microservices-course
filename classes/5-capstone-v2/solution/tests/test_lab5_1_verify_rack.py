"""Lab 5.1: build it. Check EVERY port of a rack from one photo.

The given verify-connection endpoint checks one port (tests/test_verify_connection.py).
The model already reports what it sees at every port in one call, so checking the whole
rack costs no more than checking one port: it's a loop over the wiring spec in plain Python.

These tests are given: they check your two functions and the endpoint. They use a fake
model and recorded observations: free, and the same on every run.

Run only this lab: make lab N=1
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models.connections import CableObservation, PortCheck, PortObservations, SpecCitation
from app.services.connections import (
    FakePortModel,
    check_every_port,
    get_port_model,
    overall_verdict,
)
from app.services.vision import prepare_image
from app.services.wiring import WiringRule, WiringSpec
from tests.fakes import make_png

pytestmark = pytest.mark.lab5_1

URL = "/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/verify-rack"
SPEC = WiringSpec(
    model="X",
    source="x-wiring",
    version="1.0",
    section="rear panel",
    rules=(
        WiringRule("Rx", "cable", "receive coax with a BNC plug"),
        WiringRule("REF", "nothing", "leave it open"),
    ),
)


def post_photo(client: TestClient, photo: Path, model: str = "SLR5500") -> dict:
    """Upload one photo of the rack (multipart form)."""
    response = client.post(
        URL, files={"file": (photo.name, photo.read_bytes(), "image/jpeg")}, data={"model": model}
    )
    return {"status": response.status_code, **response.json()}


def check(port: str, verdict: str) -> PortCheck:
    """A PortCheck with only what overall_verdict looks at."""
    citation = SpecCitation(id=f"x#{port}", source="x", version="1", section="s")
    return PortCheck(port=port, verdict=verdict, expected="", observed=None, reason="",
                     citation=citation)  # fmt: skip


def test_one_check_per_row_of_the_spec_in_its_order() -> None:
    seen = PortObservations(
        photo_readable=True,
        cables=[CableObservation(cable="thin coax, BNC", end_a="Rx", end_b=None)],
        empty_ports=["REF"],
        port_boxes=[],
    )
    checks = check_every_port(SPEC, seen, prepare_image(make_png(), 1024))
    assert [c.port for c in checks] == ["Rx", "REF"], "One check per rule, in the spec's order"
    assert [c.verdict for c in checks] == ["match", "match"]
    assert [c.citation.id for c in checks] == ["x-wiring-v1.0#rx", "x-wiring-v1.0#ref"], (
        "Each check cites its own row: spec.citation(rule)"
    )
    assert checks[0].expected == "receive coax with a BNC plug" and checks[1].expected == "nothing"


@pytest.mark.parametrize(
    ("verdicts", "rack"),
    [
        (["match", "match"], "match"),
        (["match", "possible_mismatch"], "possible_mismatch"),
        (["need_clearer_photo", "match"], "need_clearer_photo"),
        (["need_clearer_photo", "possible_mismatch"], "possible_mismatch"),
        ([], "need_clearer_photo"),
    ],
    ids=["all-match", "one-mismatch", "one-unclear", "mismatch-wins", "no-ports"],
)
def test_one_verdict_for_the_whole_rack(verdicts: list[str], rack: str) -> None:
    checks = [check(f"P{i}", v) for i, v in enumerate(verdicts)]
    assert overall_verdict(checks) == rack


def test_the_endpoint_checks_all_seven_ports(client: TestClient, course_data_dir: Path) -> None:
    body = post_photo(client, course_data_dir / "images" / "rack-01-slr5500-ok.jpg")
    assert body["status"] == 200, body
    assert [c["port"] for c in body["checks"]] == [
        "Tx", "Rx", "REF", "AUX", "Ethernet 1", "Ethernet 2", "AC"
    ], "One check per row of data/wiring/slr5500-wiring.md, in its order"  # fmt: skip
    assert body["verdict"] == "match"
    assert body["mismatchedPorts"] == []
    assert body["provider"] == "recorded", "Tests replay recordings: free and repeatable"


def test_a_text_file_is_refused_before_any_model_call(
    app: FastAPI, client: TestClient, tmp_path: Path
) -> None:
    fake = FakePortModel({})
    app.dependency_overrides[get_port_model] = lambda: fake
    not_a_photo = tmp_path / "notes.jpg"
    not_a_photo.write_text("not a photo")
    body = post_photo(client, not_a_photo)
    assert body["status"] == 415, body
    assert fake.calls == 0, "A request we can't answer must never cost a model call"
