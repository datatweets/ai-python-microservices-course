"""The capstone: verify one visible rack connection. Given code.

    photo -> prepare_image (Class 4)       upright, small, no EXIF
          -> observe_ports (vision model)  what it SEES at each port in the spec
          -> compare_connection (Python)   match | possible_mismatch | need_clearer_photo

Why split "see" from "decide"? Class 4 asked the model one big question ("is this rack
wired right?") and it said "ok" for rack-03, where TX and RX are swapped. Asked only what
each cable is plugged into, the same model reads rack-03 correctly. Asked to compare too,
it sometimes gets the comparison wrong, and not the same way each time. Comparing two
labels is a job for plain Python: exact, free, and the same on every run.

The port model has the three modes of every AI call in this course:
    fake      answers from data/images/ports.json (the drawings' ground truth)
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
    PortObservations,
)
from app.services import multimodal as mm
from app.services.recordings import RECORDING_MISS_WARNING
from app.services.vision import PreparedImage, to_inline_part
from app.services.wiring import WiringRule, WiringSpec, normalize_label

# HIGH (about 1,100 image tokens instead of about 540): at MEDIUM the model loses track of two
# crossing jumpers. Measured on rack-01 and rack-03; the whole call costs about $0.001.
PORTS_RESOLUTION = types.MediaResolution.MEDIA_RESOLUTION_HIGH

PORTS_PROMPT = """You are reading a photo of a radio-site equipment rack with a {model}.
Report only what you see. Don't judge whether the wiring is correct.
- cables: every cable, lead and ground strap. Follow each one from end to end along the
  cable line itself, not the tags on it, and give the printed label of the port or part at
  each end (for example "TX OUT", "TX IN", "FAN TRAY", "GND BAR"). Use null for an end that
  hangs loose, leaves the photo, or whose label you can't read.
- emptyPorts: the ports from the list below with nothing plugged in. A port is empty only
  if you can see the open socket or its bare pins; a plug seated in it is a cable end.
- portBoxes: each port from the list below that you can see, with its box_2d as
  [ymin, xmin, ymax, xmax] normalized to 0-1000.
photoReadable is false if the photo is too blurry, dark or partial to read the labels.
Ports: {ports}"""


def ports_prompt(spec: WiringSpec) -> str:
    """The prompt for one model: the same spec always gives the same prompt."""
    return PORTS_PROMPT.format(model=spec.model, ports=", ".join(spec.ports))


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
    """Answers from the drawings' ground truth; an unknown photo is "not readable"."""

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

    Unsure about anything -> need_clearer_photo. Never guess a match.
    """
    port, expected = rule.port, rule.connects_to
    if not observations.photo_readable:
        return "need_clearer_photo", None, "The photo is too blurry, dark or partial to read."
    found = cables_at(observations, port)
    empty = {normalize_label(label) for label in observations.empty_ports}
    if not found and normalize_label(port) in empty:
        return "possible_mismatch", None, f"Nothing is plugged into {port}; expected {expected}."
    if not found:
        return "need_clearer_photo", None, f"No cable can be seen at {port}: take a closer photo."
    if len(found) > 1:
        return "need_clearer_photo", None, f"More than one cable seems to end at {port}."
    other_end, _ = found[0]
    if other_end is None:
        reason = f"The cable from {port} leaves the photo, or its far label can't be read."
        return "need_clearer_photo", None, reason
    if normalize_label(other_end) == normalize_label(expected):
        return "match", other_end, f"{port} goes to {expected}, as the spec says."
    reason = f"{port} seems to go to {other_end}; the spec says {expected}. Check it on site."
    return "possible_mismatch", other_end, reason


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
