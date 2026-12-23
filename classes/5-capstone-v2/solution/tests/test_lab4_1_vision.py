"""Lab 4.1: rack-photo checks (app/services/vision.py, app/api/vision.py)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings, get_settings
from app.errors import UnsupportedMediaTypeError
from app.models.multimodal import RackCheckAnswer
from app.services.multimodal import get_vision_model
from app.services.vision import (
    RACK_CHECK_PROMPT,
    check_rack,
    prepare_image,
    to_inline_part,
)
from tests.fakes import ScriptedVisionModel, make_photo, make_png

pytestmark = pytest.mark.lab4_1

RACK_URL = f"/api/v1/inspections/{uuid.uuid4()}/rack-check"
OK = {"verdict": "ok", "findings": [], "confidence": 0.9}
FAULT = {"component": "Rx jack", "issue": "nothing is plugged into Rx", "severity": "high"}


# ---- prepare_image ----


def test_prepare_image_downscales_the_longest_side_to_1024() -> None:
    img = prepare_image(make_photo(3000, 2000))
    assert (img.width, img.height) == (1024, 683), (
        f"Got {img.width}x{img.height}. Use image.thumbnail((max_side, max_side)): "
        "it keeps the aspect ratio (3000x2000 -> 1024x683)."
    )
    assert (img.original_width, img.original_height) == (3000, 2000)


def test_prepare_image_never_makes_a_small_image_bigger() -> None:
    img = prepare_image(make_png(400, 300))
    assert (img.width, img.height) == (400, 300), "thumbnail() only shrinks; don't use resize()"


def test_prepare_image_strips_exif_including_gps() -> None:
    original = make_photo(800, 600, gps=True)
    assert Image.open(io.BytesIO(original)).getexif(), "test setup: the photo should have EXIF"
    img = prepare_image(original)
    exif = Image.open(io.BytesIO(img.data)).getexif()
    assert not exif, (
        f"The prepared image still has EXIF tags {sorted(exif)}. Save the pixels into a NEW "
        "io.BytesIO() as JPEG without passing exif=...: that drops GPS and camera data."
    )


def test_prepare_image_turns_the_photo_upright_before_dropping_exif() -> None:
    sideways = make_photo(200, 100, orientation=6)  # "rotate 90° to display"
    img = prepare_image(sideways)
    assert (img.width, img.height) == (100, 200), (
        "Call ImageOps.exif_transpose(image) first: once EXIF is gone, nobody knows the "
        "photo was sideways."
    )


def test_prepare_image_is_a_jpeg_and_keeps_the_original_sha256() -> None:
    original = make_png(640, 480)
    img = prepare_image(original)
    assert img.mime_type == "image/jpeg" and img.data[:3] == b"\xff\xd8\xff", "Re-encode as JPEG"
    assert img.sha256 == hashlib.sha256(original).hexdigest(), (
        "sha256 must be of the ORIGINAL upload (the recordings and labels use it)"
    )
    assert img.original_bytes == len(original)


def test_prepare_image_rejects_a_file_that_is_not_an_image() -> None:
    with pytest.raises(UnsupportedMediaTypeError):
        prepare_image(b"\x89PNG\r\n\x1a\n but not really a png")


# ---- to_inline_part ----


def test_inline_part_in_bytes_mode_carries_the_raw_bytes() -> None:
    img = prepare_image(make_png(64, 48))
    part = to_inline_part(img, "bytes")
    assert part == {"inline_data": {"mime_type": "image/jpeg", "data": img.data}}


def test_inline_part_in_base64_mode_is_a_bigger_string_that_decodes_back() -> None:
    img = prepare_image(make_photo(800, 600))
    data = to_inline_part(img, "base64")["inline_data"]["data"]
    assert isinstance(data, str), "base64 mode: base64.b64encode(...).decode('ascii')"
    assert base64.b64decode(data) == img.data
    assert len(data) >= len(img.data) * 4 // 3, "Base64 is about 33% bigger than the bytes"
    with pytest.raises(ValueError):
        to_inline_part(img, "hex")  # type: ignore[arg-type]


# ---- check_rack ----


def test_check_rack_sends_the_image_and_the_prompt_and_reads_the_verdict() -> None:
    img = prepare_image(make_png(64, 48))
    llm = ScriptedVisionModel({"verdict": "miswired", "findings": [FAULT], "confidence": 0.93})
    result = check_rack(img, llm)
    assert len(llm.calls) == 1, "Call llm.generate(...) exactly once"
    call = llm.calls[0]
    assert call["contents"][0] == to_inline_part(img), "Send the image first (to_inline_part)"
    assert RACK_CHECK_PROMPT in call["contents"], "Send RACK_CHECK_PROMPT with the image"
    assert call["schema"] is RackCheckAnswer and call["sha256"] == img.sha256
    assert result.verdict == "miswired" and result.findings[0].component == "Rx jack"
    assert (result.model, result.provider, result.confidence) == ("scripted-vision", "fake", 0.93)


def test_check_rack_says_cannot_tell_when_the_model_is_unsure() -> None:
    img = prepare_image(make_png(64, 48))
    result = check_rack(img, ScriptedVisionModel({**OK, "confidence": 0.4}), min_confidence=0.6)
    assert result.verdict == "cannot_tell", "confidence 0.4 < 0.6: say cannot_tell, don't guess"
    assert any(w.startswith("low-confidence") for w in result.warnings), result.warnings


def test_check_rack_treats_miswired_without_findings_as_cannot_tell() -> None:
    img = prepare_image(make_png(64, 48))
    reply = {"verdict": "miswired", "findings": [], "confidence": 0.95}
    result = check_rack(img, ScriptedVisionModel(reply))
    assert result.verdict == "cannot_tell", "A fault claim with no finding is not evidence"
    assert any(w.startswith("no-findings") for w in result.warnings), result.warnings


def test_check_rack_survives_a_reply_that_is_not_valid_json() -> None:
    img = prepare_image(make_png(64, 48))
    result = check_rack(img, ScriptedVisionModel('{"verdict": "ok", "findi'))
    assert result.verdict == "cannot_tell" and result.confidence == 0.0
    assert any(w.startswith("model-output-invalid") for w in result.warnings), (
        "Catch pydantic's ValidationError and add a 'model-output-invalid' warning"
    )


# ---- The endpoint ----


@pytest.fixture
def fake_vision_app(app: FastAPI, settings: Settings) -> FastAPI:
    """The app in fake mode: the vision model answers from data/images/labels.json."""
    from app.services.multimodal import build_vision_model

    fake = settings.model_copy(update={"llm_provider": "fake"})
    app.dependency_overrides[get_settings] = lambda: fake
    app.dependency_overrides[get_vision_model] = lambda: build_vision_model(fake)
    return app


def test_rack_check_endpoint_matches_the_labels_for_every_shipped_photo(
    fake_vision_app: FastAPI, course_data_dir: Path
) -> None:
    labels = json.loads((course_data_dir / "images" / "labels.json").read_text())
    with TestClient(fake_vision_app) as client:
        for row in labels["images"]:
            photo = (course_data_dir / "images" / row["file"]).read_bytes()
            response = client.post(RACK_URL, files={"file": (row["file"], photo, "image/png")})
            assert response.status_code == 200, f"{row['file']}: {response.text}"
            body = response.json()
            assert body["verdict"] == row["expected"]["verdict"], (
                f"{row['file']}: got {body['verdict']}. The fake answers from labels.json by "
                "the ORIGINAL file's sha256: hash the upload, not the re-encoded JPEG."
            )


def test_rack_check_endpoint_rejects_a_file_that_is_not_an_image(
    fake_vision_app: FastAPI,
) -> None:
    with TestClient(fake_vision_app) as client:
        response = client.post(RACK_URL, files={"file": ("notes.txt", b"hello", "image/png")})
    assert response.status_code == 415, "Check the magic bytes with sniff_image_type (Lab 1.5)"
    assert response.headers["content-type"].startswith("application/problem+json")
