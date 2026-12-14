"""Lab 4.0, part 1: a photo is bytes, and a smaller photo is cheaper to send.

Try it in a Python shell (`uv run python`):

    from basics.photo import read_photo, shrink
    data = read_photo("rack-01-slr5500-ok.jpg")
    print(len(data), len(shrink(data)))
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from app.paths import find_data_dir


def photo_path(name: str) -> Path:
    """A rack photo from data/images/, by its file name."""
    return find_data_dir() / "images" / name


def read_photo(name: str) -> bytes:
    """The photo's bytes, exactly as they are on disk. Given code."""
    return photo_path(name).read_bytes()


def size_of(data: bytes) -> tuple[int, int]:
    """(width, height) in pixels. Given code."""
    with Image.open(io.BytesIO(data)) as image:
        return image.size


def exif_tags(data: bytes) -> list[int]:
    """The numbers of the EXIF tags in a photo: 271 is the camera, 34853 the GPS. Given code."""
    with Image.open(io.BytesIO(data)) as image:
        return sorted(image.getexif())


def shrink(data: bytes, max_side: int = 1024) -> bytes:
    """A new JPEG of the photo, at most max_side pixels on its longest side, with no EXIF."""
    # TODO(lab4.0): Step 4.0.2: open the photo, shrink it, save it as a new JPEG.
    raise NotImplementedError(
        "TODO(lab4.0): Step 4.0.2: open the photo, shrink it, save it as a new JPEG."
    )
