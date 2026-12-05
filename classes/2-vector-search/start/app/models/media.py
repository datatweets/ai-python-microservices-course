"""Models for image uploads and the audio WebSocket messages."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from app.models.common import CamelModel

ImageContentType = Literal["image/png", "image/jpeg"]


class ImageReceipt(CamelModel):
    """What we return after storing an image (201)."""

    image_id: UUID
    inspection_id: UUID
    content_type: ImageContentType
    size_bytes: int
    sha256: str
    width: int
    height: int


class ImageBase64Request(CamelModel):
    """JSON body for POST .../images:base64, the alternative to a multipart upload."""

    content_type: ImageContentType
    data_base64: str


# ---- Audio WebSocket messages (server -> client). Each has a "type" field. ----


class AudioAck(CamelModel):
    """Sent after every binary frame."""

    type: Literal["ack"] = "ack"
    seq: int
    bytes_received: int


class AudioComplete(CamelModel):
    """Sent after the client says {"type": "end"}."""

    type: Literal["complete"] = "complete"
    total_bytes: int
    duration_seconds: float
    sha256: str


class AudioError(CamelModel):
    """Sent just before the server closes the socket because of a problem."""

    type: Literal["error"] = "error"
    code: Literal["too_large", "bad_message"]
    detail: str | None = None
