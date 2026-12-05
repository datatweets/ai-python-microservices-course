"""Binary input: rack photos (multipart or Base64) and voice questions (WebSocket stream)."""

from __future__ import annotations

import base64
import binascii
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile, WebSocket

from app.config import Settings, get_settings
from app.errors import (
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
    ValidationFailedError,
    problem_responses,
)
from app.models.common import CamelModel
from app.models.media import AudioAck, AudioError, ImageBase64Request, ImageReceipt  # noqa: F401
from app.services.media import (  # noqa: F401 (some names are used in a TODO)
    AudioBuffer,
    describe_image,
    read_limited,
    sniff_image_type,
)

router = APIRouter(tags=["media"])

# WebSocket close codes (RFC 6455). 1000 = normal, 1003 = "can't accept this data",
# 1009 = "message too big".
CLOSE_NORMAL = 1000
CLOSE_UNSUPPORTED_DATA = 1003
CLOSE_TOO_BIG = 1009


@router.post(
    "/api/v1/inspections/{inspection_id}/images",
    status_code=201,
    responses=problem_responses(413, 415, 422),
    summary="Upload a rack photo (multipart/form-data)",
)
async def upload_image(
    inspection_id: UUID,
    file: Annotated[UploadFile, File(description="A PNG or JPEG photo")],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ImageReceipt:
    """Accept a PNG or JPEG photo up to `max_image_bytes`, checked by its magic bytes."""
    data = await read_limited(file, settings.max_image_bytes)
    content_type = sniff_image_type(data)
    if content_type is None:
        raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
    return await describe_image(inspection_id, data, content_type)


@router.post(
    "/api/v1/inspections/{inspection_id}/images:base64",
    status_code=201,
    responses=problem_responses(413, 415, 422),
    summary="Upload a rack photo as Base64 in JSON",
)
async def upload_image_base64(
    inspection_id: UUID,
    body: ImageBase64Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ImageReceipt:
    """Same as the multipart upload, but the image is Base64 text inside JSON.

    Base64 makes the payload about 33% bigger and the whole thing must sit in memory,
    which is why multipart is the better choice for photos (see Lesson 1.7).
    """
    # Check the size *before* decoding: 4 Base64 characters carry 3 bytes.
    if len(body.data_base64) * 3 // 4 > settings.max_image_bytes:
        raise PayloadTooLargeError(f"Images may be at most {settings.max_image_bytes} bytes.")
    try:
        data = base64.b64decode(body.data_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValidationFailedError("dataBase64 is not valid Base64.") from exc

    content_type = sniff_image_type(data)
    if content_type is None or content_type != body.content_type:
        raise UnsupportedMediaTypeError("The data is not the PNG or JPEG image you declared.")
    return await describe_image(inspection_id, data, content_type)


async def send_message(websocket: WebSocket, message: CamelModel) -> None:
    """Send one of our message models as camelCase JSON text."""
    await websocket.send_text(message.model_dump_json())


async def close_with_error(websocket: WebSocket, error: AudioError, close_code: int) -> None:
    """Tell the client what went wrong, then close the socket with a matching code."""
    await send_message(websocket, error)
    await websocket.close(code=close_code)


def is_end_message(text: str | None) -> bool:
    """True if the text frame is the JSON {"type": "end"}."""
    try:
        message = json.loads(text or "")
    except json.JSONDecodeError:
        return False
    return isinstance(message, dict) and message.get("type") == "end"


def check_audio_limits(chunk: bytes, buffer: AudioBuffer, settings: Settings) -> AudioError | None:
    """Return a "too_large" error if this frame or the whole clip is over the limit, else None."""
    if len(chunk) > settings.max_audio_chunk_bytes:
        detail = f"Frames may be at most {settings.max_audio_chunk_bytes} bytes."
    elif buffer.total_bytes + len(chunk) > settings.max_audio_bytes:
        detail = f"A clip may be at most {settings.max_audio_bytes} bytes (30 seconds)."
    else:
        return None
    return AudioError(code="too_large", detail=detail)


@router.websocket("/ws/v1/inspections/{inspection_id}/audio")
async def audio_stream(
    websocket: WebSocket,
    inspection_id: UUID,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Receive a voice question as binary PCM16 frames; ack each one; finish on {"type":"end"}."""
    await websocket.accept()
    buffer = AudioBuffer()
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return  # the client hung up; nothing to clean up
        chunk = message.get("bytes")
        if chunk is not None:
            error = check_audio_limits(chunk, buffer, settings)
            if error is not None:
                await close_with_error(websocket, error, CLOSE_TOO_BIG)
                return
            total = buffer.add(chunk)
            await send_message(websocket, AudioAck(seq=buffer.chunk_count, bytes_received=total))
        elif is_end_message(message.get("text")):
            await send_message(websocket, buffer.complete_message())
            await websocket.close(code=CLOSE_NORMAL)
            return
        else:
            error = AudioError(code="bad_message", detail='Send binary audio or {"type":"end"}.')
            await close_with_error(websocket, error, CLOSE_UNSUPPORTED_DATA)
            return
