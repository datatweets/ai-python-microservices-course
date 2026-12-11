"""Rack-photo checks with a vision model: prepare the image, send it, read a verdict.

    raw upload  -> prepare_image     downscale to <= 1024 px, drop EXIF, re-encode   (Lab 4.1)
                -> to_inline_part    the image as an inline part: bytes or Base64     (Lab 4.1)
                -> check_rack        prompt + structured output -> RackCheck          (Lab 4.1)

Why prepare first? Not for the token bill: Gemini 3 bills an image by the media
resolution we ask for (MEDIUM: about 540 tokens), whatever its pixels or bytes. A 4000 px
phone photo is just a slower, bigger upload (and inline requests stop at 20 MB), with no
detail the model can use at that budget. EXIF can hold the GPS position of the site and
the phone's owner: never send it to a third party. Re-encoding the pixels into a new
file drops it, and the downscale happens in the same step.
"""

from __future__ import annotations

import base64  # noqa: F401 (used in a TODO)
import hashlib  # noqa: F401 (used in a TODO)
import io  # noqa: F401 (used in a TODO)
from dataclasses import dataclass
from typing import Any, Literal

from PIL import Image, ImageOps, UnidentifiedImageError  # noqa: F401 (used in a TODO)
from pydantic import ValidationError  # noqa: F401 (used in a TODO)

from app.errors import UnsupportedMediaTypeError  # noqa: F401 (used in a TODO)
from app.models.multimodal import RackCheck, RackCheckAnswer  # noqa: F401 (used in a TODO)
from app.services.multimodal import VisionModel

JPEG_QUALITY = 85
DEFAULT_MAX_SIDE = 1024
DEFAULT_MIN_CONFIDENCE = 0.6
InlineMode = Literal["bytes", "base64"]

# Given: the checklist the model applies. Rules in the prompt make the answer checkable.
RACK_CHECK_PROMPT = """You are checking a photo of a radio-site equipment rack for wiring faults.
Apply these rules to what you can see:
1. RX-200 transceiver: TX OUT must be cabled to the duplexer's TX IN, and RX IN to the
   duplexer's RX OUT. Follow each jumper from end to end and read the port labels at both
   ends: a jumper from TX OUT to RX OUT (crossed TX and RX jumpers) is a fault.
2. PX-50 amplifier shelf: RF OUT must be cabled to the duplexer's TX IN.
3. The fan lead from the fan tray must end in a plug seated in the J7 socket. A J7 socket
   with bare pins showing, or a plug lying outside the socket, is a fault.
4. Every chassis GND stud must have a green/yellow ground strap to the rack ground bar.
Answer "ok" if every rule you can check holds, "miswired" if any rule is broken (one
finding per fault), or "cannot_tell" if the photo is too blurry, dark or partial to read
the labels and cables. Never guess: when unsure, say "cannot_tell".
confidence is how sure you are of the verdict, from 0 to 1."""


@dataclass(frozen=True)
class PreparedImage:
    """An image ready to send: small, clean, re-encoded, and traceable to the original."""

    data: bytes  # the re-encoded JPEG we send
    mime_type: str
    width: int
    height: int
    original_width: int
    original_height: int
    original_bytes: int
    sha256: str  # of the ORIGINAL upload: the same photo always has the same id


def prepare_image(data: bytes, max_side: int = DEFAULT_MAX_SIDE) -> PreparedImage:
    """Downscale so the longest side is <= max_side, drop EXIF, re-encode as JPEG."""
    try:
        with Image.open(io.BytesIO(data)) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedMediaTypeError("The file starts like an image but can't be read.") from exc
    original_width, original_height = image.size
    image.thumbnail((max_side, max_side))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
    return PreparedImage(
        data=buffer.getvalue(),
        mime_type="image/jpeg",
        width=image.width,
        height=image.height,
        original_width=original_width,
        original_height=original_height,
        original_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


def to_inline_part(img: PreparedImage, mode: InlineMode = "bytes") -> dict[str, Any]:
    """The image as a Gemini inline part: {"inline_data": {"mime_type": ..., "data": ...}}."""
    if mode == "bytes":
        data: bytes | str = img.data
    elif mode == "base64":
        data = base64.b64encode(img.data).decode("ascii")
    else:
        raise ValueError(f"mode must be 'bytes' or 'base64', not {mode!r}")
    return {"inline_data": {"mime_type": img.mime_type, "data": data}}


def check_rack(
    img: PreparedImage, llm: VisionModel, *, min_confidence: float = DEFAULT_MIN_CONFIDENCE
) -> RackCheck:
    """Ask the vision model for a RackCheck. Unsure or unsupported answers become cannot_tell."""
    reply = llm.generate(
        [to_inline_part(img), RACK_CHECK_PROMPT], schema=RackCheckAnswer, image_sha256=img.sha256
    )
    warnings = list(reply.warnings)
    try:
        answer = RackCheckAnswer.model_validate_json(reply.text)
    except ValidationError:
        warnings.append("model-output-invalid: the reply did not match RackCheckAnswer")
        answer = RackCheckAnswer(verdict="cannot_tell", findings=[], confidence=0.0)
    verdict = answer.verdict
    if verdict != "cannot_tell" and answer.confidence < min_confidence:
        warnings.append(f"low-confidence: the model said {verdict} at {answer.confidence:.2f}")
        verdict = "cannot_tell"
    elif verdict == "miswired" and not answer.findings:
        warnings.append("no-findings: the model said miswired but named no fault")
        verdict = "cannot_tell"
    return RackCheck(
        verdict=verdict,
        findings=answer.findings,
        confidence=answer.confidence,
        model=reply.model,
        provider=reply.provider,
        warnings=warnings,
    )
