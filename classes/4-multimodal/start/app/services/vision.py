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
    # TODO(lab4.1): Prepare the photo for the vision model with Pillow.
    # 1. Open the bytes with Pillow. A file it can't read (UnidentifiedImageError or OSError)
    #    becomes UnsupportedMediaTypeError, so the client gets a 415.
    # 2. Turn it upright (ImageOps.exif_transpose) BEFORE the EXIF data goes away.
    # 3. Make it RGB and remember its size. Then shrink it so the longest side is at most
    #    max_side, keeping the aspect ratio and never enlarging (Image.thumbnail does both).
    # 4. Save it into a new in-memory file as JPEG at JPEG_QUALITY. A new file has no EXIF.
    # 5. Return a PreparedImage. Its sha256 is of the ORIGINAL data, not of the JPEG.
    raise NotImplementedError("TODO(lab4.1): Prepare the photo for the vision model with Pillow.")


def to_inline_part(img: PreparedImage, mode: InlineMode = "bytes") -> dict[str, Any]:
    """The image as a Gemini inline part: {"inline_data": {"mime_type": ..., "data": ...}}."""
    # TODO(lab4.1): Build the inline part, with raw bytes or a Base64 string.
    # Return {"inline_data": {"mime_type": ..., "data": ...}}, where data is:
    #   mode "bytes":  the JPEG bytes as they are (the SDK Base64-encodes them on the way out);
    #   mode "base64": a Base64 *str*, what you would put in a JSON body yourself (33% bigger);
    #   anything else: raise ValueError.
    raise NotImplementedError(
        "TODO(lab4.1): Build the inline part, with raw bytes or a Base64 string."
    )


def check_rack(
    img: PreparedImage, llm: VisionModel, *, min_confidence: float = DEFAULT_MIN_CONFIDENCE
) -> RackCheck:
    """Ask the vision model for a RackCheck. Unsure or unsupported answers become cannot_tell."""
    # TODO(lab4.1): Ask the model, parse its JSON, and be honest when it is unsure.
    # 1. Call llm.generate once: the image part first, then RACK_CHECK_PROMPT, with
    #    schema=RackCheckAnswer and the image's sha256 (recordings are keyed by it).
    # 2. Parse reply.text into a RackCheckAnswer. If it doesn't fit (ValidationError): verdict
    #    "cannot_tell", no findings, confidence 0 and a "model-output-invalid: ..." warning.
    # 3. Downgrade to "cannot_tell", with a warning, when the confidence is below
    #    min_confidence ("low-confidence: ...") or a "miswired" names no finding
    #    ("no-findings: ..."). The tests check only these warning prefixes.
    # 4. Return a RackCheck: the (maybe changed) verdict, the findings, the model's confidence,
    #    reply.model, reply.provider, and the reply's warnings plus yours.
    raise NotImplementedError(
        "TODO(lab4.1): Ask the model, parse its JSON, and be honest when it is unsure."
    )
