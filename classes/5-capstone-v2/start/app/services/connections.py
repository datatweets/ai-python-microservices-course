"""The capstone: verify one visible rack connection. Given code.

    photo -> prepare_image (Day 4)       upright, small, no EXIF
          -> observe_ports (vision model)  what it SEES at each port in the spec
          -> compare_connection (Python)   match | possible_mismatch | need_clearer_photo

Why split "see" from "decide"? Asking a model one big question ("is this rack wired
right?") mixes two jobs: reading the photo and applying the rules. Asked only what is
plugged into each port, the model's answer can be checked against the photo. Applying
the rule ("Rx must have a cable, REF must stay empty") is a job for plain Python: exact,
free, and the same on every run.

The port model has the three modes of every AI call in this course:
    fake      answers from data/images/ports.json (the photos' ground truth)
    recorded  replays data/recordings/ports/<key>.json, keyed by (model, prompt, image)
    gemini    a live call with structured output (costs money)
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.models.connections import (
    ConnectionVerdict,
    PixelBox,
    PortBox,
    PortCheck,
    PortObservations,
)
from app.services import multimodal as mm
from app.services.recordings import RECORDING_MISS_WARNING
from app.services.vision import PreparedImage, to_inline_part
from app.services.wiring import WiringRule, WiringSpec, normalize_label

# HIGH (about 1,100 image tokens instead of about 540): small printed labels such as Rx and REF
# need it. The whole call costs about $0.001.
PORTS_RESOLUTION = types.MediaResolution.MEDIA_RESOLUTION_HIGH

PORTS_PROMPT = """You are reading a photo of the rear panel of a {model} in a radio-site rack.
Report only what you see. Don't judge whether the wiring is correct.
- cables: every cable plugged into a port from the list below. Look at the connector
  itself, where the plug meets the jack, not where the cable runs. Give the printed label
  of that port at one end (for example "Rx" or "Ethernet 1"), and the label at the other
  end if you can see it. Use null for an end that leaves the photo or can't be read.
- emptyPorts: the ports from the list below with nothing plugged in. A port is empty only
  if you can see the open socket; a plug seated in it is a cable end.
- portBoxes: each port from the list below that you can see, with its box_2d as
  [ymin, xmin, ymax, xmax] normalized to 0-1000.
photoReadable is false if the photo is too blurry, dark or partial to read the labels.
Ports: {ports}"""


# How the prompt names each model (an unknown model is named by its id).
MODEL_NAMES = {"SLR5500": "Motorola SLR 5500 repeater"}


def ports_prompt(spec: WiringSpec) -> str:
    """The prompt for one model: the same spec always gives the same prompt."""
    name = MODEL_NAMES.get(spec.model, spec.model)
    return PORTS_PROMPT.format(model=name, ports=", ".join(spec.ports))


def observation_key(model: str, prompt: str, image_sha256: str) -> str:
    """How port observations are recorded: model, exact prompt and the original image."""
    return mm.short_key(f"{model}\n{prompt}\n{image_sha256}")


# ---- The port model in its three modes ----


UNREADABLE = {"photoReadable": False, "cables": [], "emptyPorts": [], "portBoxes": []}


def load_port_truth(data_dir: Path | None) -> dict[str, dict[str, Any]]:
    """sha256 -> the photo's observations, from data/images/ports.json."""
    doc = mm.read_json(data_dir / "images" / "ports.json") if data_dir else None
    return {row["sha256"]: row["observations"] for row in (doc or {}).get("images", [])}


class FakePortModel:
    """Answers from the photos' ground truth; an unknown photo is "not readable"."""

    def __init__(self, truth: dict[str, dict[str, Any]], model: str = "fake-vision") -> None:
        self.truth, self.model = truth, model
        self.calls = 0

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> mm.ModelReply:
        """The ground truth for this photo as JSON (no port boxes: the fake can't see)."""
        self.calls += 1
        answer = self.truth.get(image_sha256, UNREADABLE)
        text = PortObservations.model_validate(answer).model_dump_json()
        return mm.ModelReply(text, "fake", self.model, 0, 0)


class RecordedPortModel:
    """Replays data/recordings/ports/<key>.json; a miss asks the fake and says so."""

    def __init__(self, model: str, directory: Path, fallback: FakePortModel) -> None:
        self.model, self.directory, self.fallback = model, directory, fallback

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> mm.ModelReply:
        """The recorded reply for this prompt and photo, or the fake's with a warning."""
        prompt = next(part for part in contents if isinstance(part, str))
        key = observation_key(self.model, prompt, image_sha256)
        record = mm.read_json(self.directory / f"{key}.json")
        if record is None:
            reply = self.fallback.generate(contents, schema=schema, image_sha256=image_sha256)
            reply.warnings.append(RECORDING_MISS_WARNING)
            return reply
        usage = record["response"]["usage"]
        return mm.ModelReply(
            record["response"]["content"],
            "recorded",
            self.model,
            usage["input_tokens"],
            usage["output_tokens"],
        )


def build_port_model(settings: Settings) -> mm.VisionModel:
    """The port model for `llm_provider`: fake, recorded (default) or gemini."""
    data_dir = mm.data_dir_or_none(settings)
    fake = FakePortModel(load_port_truth(data_dir))
    if settings.llm_provider == "fake":
        return fake
    if settings.llm_provider == "gemini":
        client = mm.gemini_client(settings)
        return mm.GeminiVisionModel(
            client, settings.vision_model, settings.ports_max_output_tokens, PORTS_RESOLUTION
        )
    folder = (data_dir or Path("data")) / "recordings" / "ports"
    return RecordedPortModel(settings.vision_model, folder, fake)


def get_port_model(settings: Annotated[Settings, Depends(get_settings)]) -> mm.VisionModel:
    """FastAPI dependency: the port model (one per configuration)."""
    return mm._cached("ports", settings, build_port_model)  # noqa: SLF001 (same package)


# ---- See, then decide ----


def observe_ports(
    img: PreparedImage, llm: mm.VisionModel, spec: WiringSpec
) -> tuple[PortObservations, mm.ModelReply]:
    """Ask the model what it sees at the spec's ports. Unparseable output = not readable."""
    reply = llm.generate(
        [to_inline_part(img), ports_prompt(spec)], schema=PortObservations, image_sha256=img.sha256
    )
    try:
        return PortObservations.model_validate_json(reply.text), reply
    except ValidationError:
        reply.warnings.append("model-output-invalid: the reply did not match PortObservations")
        return PortObservations(
            photo_readable=False, cables=[], empty_ports=[], port_boxes=[]
        ), reply


# ---- Lab 5.4: a photo too small to read never reaches the model ----

TOO_SMALL_WARNING = "photo-too-small: the port labels can't be read; take a closer photo"


def photo_is_too_small(img: PreparedImage, min_side: int) -> bool:
    """True if the ORIGINAL photo's shorter side has fewer than `min_side` pixels."""
    # TODO(lab5.4): Is this photo too small to read the port labels?
    # The original upload's size is img.original_width and img.original_height (img.width
    # and img.height are after downscaling: don't use those). Take the shorter of the two.
    return False  # no check yet: every photo goes to the model


def look_at_rack(
    img: PreparedImage, llm: mm.VisionModel, spec: WiringSpec, settings: Settings
) -> tuple[PortObservations, mm.ModelReply]:
    """What the model sees at each port; a photo too small to read is "not readable", free."""
    if photo_is_too_small(img, settings.min_photo_side):
        text = PortObservations.model_validate(UNREADABLE).model_dump_json()
        reply = mm.ModelReply(text, settings.llm_provider, llm.model, 0, 0, [TOO_SMALL_WARNING])
        return PortObservations.model_validate(UNREADABLE), reply
    return observe_ports(img, llm, spec)


def cables_at(observations: PortObservations, port: str) -> list[tuple[str | None, str]]:
    """Every cable with one end at this port: (the label at its other end, the cable)."""
    wanted = normalize_label(port)
    found = []
    for cable in observations.cables:
        ends = [cable.end_a, cable.end_b]
        for here, there in (ends, ends[::-1]):
            if here is not None and normalize_label(here) == wanted:
                found.append((there, cable.cable))
                break
    return found


def compare_connection(
    rule: WiringRule, observations: PortObservations
) -> tuple[ConnectionVerdict, str | None, str]:
    """Plain Python decides: (verdict, what the photo shows, a reason a technician can act on).

    What the photo shows at the port is "cable" or "nothing" (None: we can't tell).
    Unsure about anything -> need_clearer_photo. Never guess a match.
    """
    port = rule.port
    if not observations.photo_readable:
        return "need_clearer_photo", None, "The photo is too blurry, dark or partial to read."
    found = cables_at(observations, port)
    empty = normalize_label(port) in {normalize_label(label) for label in observations.empty_ports}
    if empty and found:
        return "need_clearer_photo", None, f"{port} appears both connected and empty."
    if not empty and not found:
        return "need_clearer_photo", None, f"{port} can't be seen clearly: take a closer photo."
    if len(found) > 1:
        return "need_clearer_photo", None, f"More than one cable seems to be plugged into {port}."
    observed = "nothing" if empty else "cable"
    if observed == rule.must_have:
        if observed == "nothing":
            return "match", observed, f"{port} is empty, as the spec says."
        return "match", observed, f"{port} has a cable ({found[0][1]}), as the spec says."
    if rule.must_have == "cable":
        return (
            "possible_mismatch",
            observed,
            f"Nothing is plugged into {port}; the spec says: {rule.cable}.",
        )
    reason = f"A cable ({found[0][1]}) is plugged into {port}; the spec says to leave it empty."
    return "possible_mismatch", observed, reason + " Check it on site."


def find_box(observations: PortObservations, port: str) -> PortBox | None:
    """Where the model saw this port (case and spacing ignored), or None."""
    wanted = normalize_label(port)
    return next((b for b in observations.port_boxes if normalize_label(b.port) == wanted), None)


def pixel_box(found: PortBox | None, img: PreparedImage) -> PixelBox | None:
    """The port's 0-1000 box as pixels of the ORIGINAL photo (what the client displays)."""
    if found is None:
        return None
    ymin, xmin, ymax, xmax = found.box_2d
    width, height = img.original_width, img.original_height
    return PixelBox(
        x=round(xmin / 1000 * width),
        y=round(ymin / 1000 * height),
        width=round((xmax - xmin) / 1000 * width),
        height=round((ymax - ymin) / 1000 * height),
    )


# ---- Lab 5.1: every port, from one photo ----


def check_every_port(
    spec: WiringSpec, observations: PortObservations, img: PreparedImage
) -> list[PortCheck]:
    """One PortCheck per row of the spec, in the spec's order. No model call: Python decides."""
    # TODO(lab5.1): One PortCheck per row of the spec.
    # For each rule in spec.rules: verdict, observed, reason = compare_connection(rule,
    # observations). Then make a PortCheck with the port, the verdict, rule.expected, the
    # observed value, the reason, spec.citation(rule), and the box:
    # pixel_box(find_box(observations, rule.port), img). verify_connection in
    # app/api/connections.py does the same for one port: read it first.
    raise NotImplementedError("TODO(lab5.1): One PortCheck per row of the spec.")


def overall_verdict(checks: Sequence[PortCheck]) -> ConnectionVerdict:
    """One verdict for the whole rack: a mismatch anywhere wins, then any doubt."""
    # TODO(lab5.1): One verdict for the whole rack.
    # Any port "possible_mismatch"? -> "possible_mismatch" (that's what the technician must
    # see first). Else any port "need_clearer_photo", or no ports at all? ->
    # "need_clearer_photo". Else every port matched: "match".
    raise NotImplementedError("TODO(lab5.1): One verdict for the whole rack.")
