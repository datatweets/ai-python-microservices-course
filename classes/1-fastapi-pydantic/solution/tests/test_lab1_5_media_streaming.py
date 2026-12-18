"""Lab 1.5: image uploads (multipart and Base64) and the audio WebSocket."""

from __future__ import annotations

import base64
import hashlib
import json
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.websockets import WebSocketDisconnect

from app.config import Settings, get_settings
from app.services.media import sniff_image_type
from tests.fakes import make_jpeg, make_png

pytestmark = pytest.mark.lab1_5

INSPECTION_ID = str(uuid.uuid4())
IMAGES_URL = f"/api/v1/inspections/{INSPECTION_ID}/images"
AUDIO_URL = f"/ws/v1/inspections/{INSPECTION_ID}/audio"


@pytest.fixture
def too_large_jpg(settings: Settings) -> bytes:
    """A "JPEG" one byte over the limit. Generated here, so it is never committed to git."""
    return b"\xff\xd8\xff\xe0" + bytes(settings.max_image_bytes - 3)


@pytest.fixture
def small_limits_client(app: FastAPI) -> TestClient:
    """A client whose audio limits are tiny, to test the "too_large" path quickly."""
    tiny = Settings(  # type: ignore[call-arg]
        _env_file=None, environment="test", max_audio_chunk_bytes=100, max_audio_bytes=250
    )
    app.dependency_overrides[get_settings] = lambda: tiny
    return TestClient(app)


# ---- Magic bytes (app/services/media.py) ----


def test_sniff_image_type_recognizes_png_and_jpeg() -> None:
    assert sniff_image_type(make_png()) == "image/png"
    assert sniff_image_type(b"\xff\xd8\xff\xe0rest-of-jpeg") == "image/jpeg"


def test_sniff_image_type_rejects_everything_else() -> None:
    for data in [b"", b"just some text", b"GIF89a....", b"\x89PNX\r\n\x1a\n"]:
        assert sniff_image_type(data) is None, f"{data[:10]!r} is not a PNG or JPEG"


# ---- Multipart upload (app/api/media.py) ----


def test_upload_valid_png_returns_receipt(client: TestClient) -> None:
    png = make_png(width=40, height=30)
    files = {"file": ("rack.png", png, "image/png")}
    response = client.post(IMAGES_URL, files=files)
    assert response.status_code == 201, response.text
    receipt = response.json()
    assert receipt["inspectionId"] == INSPECTION_ID
    assert receipt["contentType"] == "image/png"
    assert (receipt["width"], receipt["height"]) == (40, 30), "Width and height come from Pillow"
    assert receipt["sizeBytes"] == len(png)
    assert receipt["sha256"] == hashlib.sha256(png).hexdigest()


def test_upload_fake_png_returns_415(client: TestClient) -> None:
    files = {"file": ("not-really-a-png.png", b"I am a text file", "image/png")}
    response = client.post(IMAGES_URL, files=files)
    assert response.status_code == 415, (
        "The name and Content-Type say PNG, but the bytes don't. Check the magic bytes"
    )


def test_upload_too_large_returns_413(client: TestClient, too_large_jpg: bytes) -> None:
    files = {"file": ("too-large.jpg", too_large_jpg, "image/jpeg")}
    response = client.post(IMAGES_URL, files=files)
    assert response.status_code == 413, "Use read_limited(file, settings.max_image_bytes)"


def post_image(client: TestClient, name: str, data: bytes, declared_type: str) -> dict:
    """Upload and return the receipt. Fails clearly if the endpoint trusts the declared type."""
    files = {"file": (name, data, declared_type)}
    try:
        response = client.post(IMAGES_URL, files=files)
    except ValidationError as exc:
        pytest.fail(
            f"The receipt got contentType={declared_type!r} from the client's header. "
            f"Use sniff_image_type(data), not file.content_type. ({exc.error_count()} error)"
        )
    assert response.status_code == 201, (
        f"A real image declared as {declared_type!r} was rejected ({response.status_code}). "
        "Judge the bytes with sniff_image_type, not the declared Content-Type"
    )
    return response.json()


def test_upload_ignores_a_wrong_declared_type(client: TestClient) -> None:
    receipt = post_image(client, "rack.bin", make_png(), "application/octet-stream")
    assert receipt["contentType"] == "image/png"
    receipt = post_image(client, "rack.png", make_jpeg(), "image/png")  # a JPEG, mislabeled
    assert receipt["contentType"] == "image/jpeg", (
        "This file is a JPEG that claims to be a PNG. The receipt must say what the bytes are"
    )


def test_upload_never_reads_more_than_the_limit_plus_one(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    limit = 10_000
    small = Settings(_env_file=None, environment="test", max_image_bytes=limit)  # type: ignore[call-arg]
    app.dependency_overrides[get_settings] = lambda: small

    # A "spy": wrap UploadFile.read to count every byte the endpoint pulls out of the upload.
    original_read = UploadFile.read
    bytes_read = 0

    async def spy_read(self: UploadFile, size: int = -1) -> bytes:
        nonlocal bytes_read
        chunk = await original_read(self, size)
        bytes_read += len(chunk)
        return chunk

    monkeypatch.setattr(UploadFile, "read", spy_read)
    huge = b"\xff\xd8\xff\xe0" + bytes(200_000)  # 20x the limit
    with TestClient(app) as client:
        response = client.post(IMAGES_URL, files={"file": ("huge.jpg", huge, "image/jpeg")})
    # Check how much was read FIRST: that is the mistake this test is about.
    assert 0 < bytes_read <= limit + 1, (
        f"The endpoint read {bytes_read} bytes for a {limit}-byte limit. Read with "
        "read_limited(file, settings.max_image_bytes), not file.read(), so a huge upload "
        "never sits in memory"
    )
    assert response.status_code == 413


def test_base64_upload_gives_the_same_receipt(client: TestClient) -> None:
    png = make_png(width=12, height=8)
    body = {"contentType": "image/png", "dataBase64": base64.b64encode(png).decode()}
    response = client.post(f"{IMAGES_URL}:base64", json=body)
    assert response.status_code == 201, response.text
    assert (response.json()["width"], response.json()["height"]) == (12, 8)


# ---- Audio WebSocket (app/api/media.py) ----


@pytest.mark.bonus
def test_audio_socket_acks_each_frame_and_completes(client: TestClient) -> None:
    frames = [b"\x01\x00" * 4000, b"\x02\x00" * 4000, b"\x03\x00" * 8000]  # 8000 + 8000 + 16000
    with client.websocket_connect(AUDIO_URL) as ws:
        for seq, frame in enumerate(frames, start=1):
            ws.send_bytes(frame)
            ack = ws.receive_json()
            total = sum(len(f) for f in frames[:seq])
            assert ack == {"type": "ack", "seq": seq, "bytesReceived": total}, f"Bad ack: {ack}"
        ws.send_text(json.dumps({"type": "end"}))
        done = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert done["type"] == "complete"
    assert done["totalBytes"] == 32_000
    assert done["durationSeconds"] == 1.0, "32 000 bytes of 16 kHz PCM16 is 1.00 second"
    assert done["sha256"] == hashlib.sha256(b"".join(frames)).hexdigest()
    assert closed.value.code == 1000, "Close normally (1000) after 'complete'"


@pytest.mark.bonus
def test_audio_socket_rejects_a_frame_that_is_too_big(small_limits_client: TestClient) -> None:
    with small_limits_client.websocket_connect(AUDIO_URL) as ws:
        ws.send_bytes(b"\x00" * 101)  # limit is 100 per frame
        error = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert error["type"] == "error" and error["code"] == "too_large"
    assert closed.value.code == 1009, "Close with 1009 (message too big)"


@pytest.mark.bonus
def test_audio_socket_rejects_a_clip_that_is_too_long(small_limits_client: TestClient) -> None:
    with small_limits_client.websocket_connect(AUDIO_URL) as ws:
        for _ in range(2):
            ws.send_bytes(b"\x00" * 100)
            assert ws.receive_json()["type"] == "ack"
        ws.send_bytes(b"\x00" * 100)  # 300 bytes in total, limit is 250
        error = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert error["code"] == "too_large", "Check the running total against max_audio_bytes"
    assert closed.value.code == 1009


@pytest.mark.bonus
def test_audio_socket_rejects_bad_text_messages(client: TestClient) -> None:
    with client.websocket_connect(AUDIO_URL) as ws:
        ws.send_text("hello?")
        error = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert error["type"] == "error" and error["code"] == "bad_message", f"Bad reply: {error}"
    assert closed.value.code == 1003, "Close with 1003 (unsupported data)"
