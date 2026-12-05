"""Helpers for binary data: image type sniffing, size limits, receipts and audio buffers."""

from __future__ import annotations

import asyncio
import hashlib
import io
import uuid

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.errors import PayloadTooLargeError, UnsupportedMediaTypeError
from app.models.media import AudioComplete, ImageContentType, ImageReceipt

# "Magic bytes": the first bytes of a file that say what it really is.
# The file name and the declared Content-Type are just claims; these bytes are evidence.
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

READ_CHUNK_BYTES = 64 * 1024

# Our audio format: raw PCM16 (2 bytes per sample), mono, 16 000 samples per second.
SAMPLE_RATE_HZ = 16_000
BYTES_PER_SAMPLE = 2


def sniff_image_type(data: bytes) -> ImageContentType | None:
    """Return "image/png" or "image/jpeg" based on the magic bytes, or None for anything else."""
    # TODO(lab1.5): Return the image type from the magic bytes.
    # Compare the first bytes with PNG_MAGIC and JPEG_MAGIC.
    # bytes has .startswith(), just like str. Return None if neither matches.
    raise NotImplementedError("TODO(lab1.5): Return the image type from the magic bytes.")


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and stop with a 413 as soon as it passes `max_bytes`."""
    # Note: Starlette has already spooled the upload to memory/disk by now. In production,
    # also cap the request body at the proxy, like Kestrel's MaxRequestBodySize.
    buffer = bytearray()
    while True:
        # Ask for at most ONE byte more than we allow: enough to notice "too big",
        # never enough to load a huge file into memory.
        want = min(READ_CHUNK_BYTES, max_bytes + 1 - len(buffer))
        chunk = await upload.read(want)
        if not chunk:
            return bytes(buffer)
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise PayloadTooLargeError(f"Images may be at most {max_bytes} bytes.")


def image_size(data: bytes) -> tuple[int, int]:
    """Return (width, height) using Pillow. A file that only *looks* like an image gets a 415."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            return image.size
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedMediaTypeError("The file starts like an image but can't be read.") from exc


def make_image_receipt(
    inspection_id: uuid.UUID, data: bytes, content_type: ImageContentType
) -> ImageReceipt:
    """Describe a stored image: id, size, SHA-256 and dimensions."""
    width, height = image_size(data)
    return ImageReceipt(
        image_id=uuid.uuid4(),
        inspection_id=inspection_id,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        width=width,
        height=height,
    )


async def describe_image(
    inspection_id: uuid.UUID, data: bytes, content_type: ImageContentType
) -> ImageReceipt:
    """Build the receipt on a worker thread, so decoding never blocks the event loop.

    Why a thread? Pillow and SHA-256 are plain, blocking CPU work. Inside an `async def`,
    blocking work freezes the ONE event-loop thread, so every other upload, health check
    and WebSocket waits (see drills/blocking_demo.py). asyncio.to_thread runs it on a
    worker thread instead, like `await Task.Run(...)` in C#. Try scripts/upload_burst.py.
    """
    return await asyncio.to_thread(make_image_receipt, inspection_id, data, content_type)


class AudioBuffer:
    """Collects PCM16 chunks and keeps a running SHA-256 (so we never re-read the data)."""

    def __init__(self) -> None:
        self.chunks: list[bytes] = []
        self.total_bytes = 0
        self._hash = hashlib.sha256()

    def add(self, chunk: bytes) -> int:
        """Append one chunk and return the new total size."""
        self.chunks.append(chunk)
        self.total_bytes += len(chunk)
        self._hash.update(chunk)
        return self.total_bytes

    @property
    def chunk_count(self) -> int:
        """How many frames we have received (the "seq" of the last ack)."""
        return len(self.chunks)

    @property
    def sha256(self) -> str:
        """Hex SHA-256 of everything received so far."""
        return self._hash.hexdigest()

    @property
    def duration_seconds(self) -> float:
        """How many seconds of audio we have, rounded to 2 decimals."""
        return round(self.total_bytes / (SAMPLE_RATE_HZ * BYTES_PER_SAMPLE), 2)

    def audio(self) -> bytes:
        """All the audio as one bytes object (Class 4 sends this to speech-to-text)."""
        return b"".join(self.chunks)

    def complete_message(self) -> AudioComplete:
        """The final {"type": "complete", ...} message for the client."""
        return AudioComplete(
            total_bytes=self.total_bytes,
            duration_seconds=self.duration_seconds,
            sha256=self.sha256,
        )
