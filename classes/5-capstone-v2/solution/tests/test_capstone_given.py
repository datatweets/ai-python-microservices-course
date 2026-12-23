"""Given code for the capstone: wiring specs, see-then-decide, recordings (no lab marker)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.models.connections import CableObservation, PortBox, PortObservations
from app.services.connections import (
    FakePortModel,
    RecordedPortModel,
    compare_connection,
    load_port_truth,
    observation_key,
    observe_ports,
    pixel_box,
    ports_prompt,
)
from app.services.multimodal import ModelReply
from app.services.recordings import RECORDING_MISS_WARNING
from app.services.vision import prepare_image
from app.services.wiring import WiringRule, load_wiring_specs, normalize_label, parse_spec
from tests.fakes import make_png

RX = WiringRule("Rx", "cable", "receive coax with a BNC plug")
REF = WiringRule("REF", "nothing", "no external reference: leave it open")
SPEC = """# X wiring

Source: x-wiring · Version: 1.0 · Section: rear panel

| Port | Must have | Cable |
| --- | --- | --- |
| Rx | cable | receive coax with a BNC plug |
| REF | nothing | no external reference: leave it open |
"""


def seen(*cables: tuple[str | None, str | None], empty: tuple[str, ...] = ()) -> PortObservations:
    """Observations of a readable photo with these (endA, endB) cables."""
    return PortObservations(
        photo_readable=True,
        cables=[CableObservation(cable="coax", end_a=a, end_b=b) for a, b in cables],
        empty_ports=list(empty),
        port_boxes=[],
    )


# ---- The wiring specs ----


def test_parse_spec_reads_the_source_line_and_every_row() -> None:
    spec = parse_spec("X", SPEC)
    assert (spec.source, spec.version, spec.section) == ("x-wiring", "1.0", "rear panel")
    assert spec.ports == ["Rx", "REF"]
    assert spec.rule_for(" rx ") == spec.rules[0] and spec.rule_for("Tx") is None
    assert spec.citation(spec.rules[0]).id == "x-wiring-v1.0#rx"
    assert (spec.rules[0].expected, spec.rules[1].expected) == (
        "receive coax with a BNC plug",
        "nothing",
    )


def test_a_spec_without_a_source_line_is_an_error() -> None:
    with pytest.raises(ValueError, match="Source"):
        parse_spec("X", SPEC.replace("Source:", "From:"))


def test_a_rule_must_say_cable_or_nothing() -> None:
    with pytest.raises(ValueError, match="cable or nothing"):
        parse_spec("X", SPEC.replace("| Rx | cable |", "| Rx | maybe |"))


def test_the_shipped_spec_covers_the_slr5500_rear_panel(course_data_dir: Path) -> None:
    specs = load_wiring_specs(course_data_dir)
    assert sorted(specs) == ["SLR5500"]
    spec = specs["SLR5500"]
    assert spec.ports == ["Tx", "Rx", "REF", "AUX", "Ethernet 1", "Ethernet 2", "AC"]
    rx, ref = spec.rule_for("RX"), spec.rule_for("ref")
    assert rx is not None and rx.must_have == "cable" and "BNC" in rx.cable
    assert ref is not None and ref.must_have == "nothing"
    assert load_wiring_specs(None) == {}


def test_normalize_label() -> None:
    assert normalize_label(" ethernet_1 ") == normalize_label("Ethernet  1") == "ETHERNET 1"


# ---- Python decides ----


@pytest.mark.parametrize(
    ("rule", "observations", "verdict", "observed"),
    [
        (RX, seen(("Rx", None)), "match", "cable"),
        (RX, seen((None, "rx")), "match", "cable"),  # either end, any case
        (RX, seen(empty=("Rx",)), "possible_mismatch", "nothing"),
        (REF, seen(empty=("REF",)), "match", "nothing"),
        (REF, seen(("REF", None)), "possible_mismatch", "cable"),
        (RX, seen(("Rx", None), empty=("rx",)), "need_clearer_photo", None),
        (RX, seen(("Tx", None)), "need_clearer_photo", None),  # Rx neither cabled nor empty
        (RX, seen(("Rx", None), ("Rx", None)), "need_clearer_photo", None),
        (
            RX,
            PortObservations(photo_readable=False, cables=[], empty_ports=[], port_boxes=[]),
            "need_clearer_photo",
            None,
        ),
    ],
    ids=[
        "cable-match",
        "either-end",
        "missing-cable",
        "empty-match",
        "cable-on-empty-port",
        "contradiction",
        "not-seen",
        "two",
        "blurry",
    ],
)
def test_compare_connection(
    rule: WiringRule, observations: PortObservations, verdict: str, observed: str | None
) -> None:
    got_verdict, got_observed, reason = compare_connection(rule, observations)
    assert (got_verdict, got_observed) == (verdict, observed)
    assert rule.port in reason or verdict == "need_clearer_photo"


def test_pixel_box_scales_to_the_original_photo() -> None:
    img = prepare_image(make_png(2000, 1000))  # sent at 1024 x 512
    box = pixel_box(PortBox(port="Rx", box_2d=[500, 250, 600, 300]), img)
    assert box is not None and box.model_dump() == {"x": 500, "y": 500, "width": 100, "height": 100}
    assert pixel_box(None, img) is None


def test_unparseable_model_output_is_need_clearer_photo(course_data_dir: Path) -> None:
    class Garbage:
        model = "garbage"

        def generate(self, contents, *, schema, image_sha256):  # noqa: ANN001, ANN201
            return ModelReply("not json", "gemini", self.model)

    spec = load_wiring_specs(course_data_dir)["SLR5500"]
    observations, reply = observe_ports(prepare_image(make_png()), Garbage(), spec)
    assert not observations.photo_readable
    assert reply.warnings[0].startswith("model-output-invalid")
    assert compare_connection(spec.rules[0], observations)[0] == "need_clearer_photo"


# ---- The shipped data and recordings ----


def test_ground_truth_covers_every_labelled_photo(course_data_dir: Path) -> None:
    labels = json.loads((course_data_dir / "images" / "labels.json").read_text())["images"]
    truth = load_port_truth(course_data_dir)
    assert set(truth) == {row["sha256"] for row in labels}
    for observations in truth.values():
        PortObservations.model_validate(observations)  # the same shape the model fills in


def test_every_photo_has_a_recording_for_its_prompt(course_data_dir: Path) -> None:
    """A changed prompt or spec changes the key: re-record with `make record-multimodal`."""
    labels = json.loads((course_data_dir / "images" / "labels.json").read_text())["images"]
    specs = load_wiring_specs(course_data_dir)
    for row in labels:
        prompt = ports_prompt(specs[row["model"]])
        key = observation_key("gemini-3.5-flash-lite", prompt, row["sha256"])
        path = course_data_dir / "recordings" / "ports" / f"{key}.json"
        assert path.is_file(), f"No port recording for {row['file']}: STEP=ports"
        record = json.loads(path.read_text())
        PortObservations.model_validate_json(record["response"]["content"])


def test_a_recording_miss_falls_back_to_the_fake_and_says_so(tmp_path: Path) -> None:
    fake = FakePortModel({})
    recorded = RecordedPortModel("gemini-3.5-flash-lite", tmp_path, fake)
    reply = recorded.generate(["a prompt"], schema=PortObservations, image_sha256="0" * 64)
    assert reply.provider == "fake" and RECORDING_MISS_WARNING in reply.warnings
    assert not PortObservations.model_validate_json(reply.text).photo_readable
