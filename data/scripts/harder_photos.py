"""Make the harder rack photos and the rack test set: data/eval/rack_photos.json.

Run from the repo root:  uv run --with pillow python data/scripts/harder_photos.py

Day 5 evaluates the every-port rack check on 13 labelled photos: the four in
data/images/, and nine harder versions of them in data/images/harder/. Each harder photo
is one of the four with ONE thing made worse, the way real site photos go wrong: too
dark, washed out, tilted, cut off, tiny, heavily compressed, or turned sideways. They are
made here with Pillow, so anyone can make them again and get the same files.

rack_photos.json gives, for every photo, the verdict each wiring-spec port should get:
  match               the port is as the spec says
  possible_mismatch   the port is not as the spec says (a fault the technician must see)
  need_clearer_photo  nobody could tell from this photo (blurry, or the port is cut off)
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageEnhance

DATA = Path(__file__).resolve().parent.parent
IMAGES = DATA / "images"
HARDER = IMAGES / "harder"
PORTS = ["Tx", "Rx", "REF", "AUX", "Ethernet 1", "Ethernet 2", "AC"]
LEFT = ["AUX", "Ethernet 1", "Ethernet 2", "AC"]  # the left half of the rear panel
RIGHT = ["Tx", "Rx", "REF"]  # the right half

OK, RX_ON_REF, RX_EMPTY, BLURRY = (
    "rack-01-slr5500-ok.jpg",
    "rack-02-slr5500-rx-on-ref.jpg",
    "rack-03-slr5500-rx-empty.jpg",
    "rack-04-slr5500-blurry.jpg",
)

# What each original shows: the ports that are NOT as the spec says.
FAULTS = {OK: [], RX_ON_REF: ["Rx", "REF"], RX_EMPTY: ["Rx"], BLURRY: []}
SHOWS = {
    OK: "correct wiring",
    RX_ON_REF: "the receive coax is on REF; Rx is empty",
    RX_EMPTY: "no receive coax: Rx is empty",
    BLURRY: "correct wiring, but too blurry to read",
}


def dark(im: Image.Image) -> Image.Image:
    return ImageEnhance.Brightness(im).enhance(0.22)


def washed_out(im: Image.Image) -> Image.Image:
    return ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.7)).enhance(0.55)


def tiny(im: Image.Image) -> Image.Image:
    return im.resize((480, 270), Image.Resampling.LANCZOS)


def tilted(im: Image.Image) -> Image.Image:
    return im.rotate(18, resample=Image.Resampling.BICUBIC, fillcolor=(60, 60, 60))


def sideways(im: Image.Image) -> Image.Image:
    return im.transpose(Image.Transpose.ROTATE_90)


def cut_off_right(im: Image.Image) -> Image.Image:
    return im.crop((0, 0, 1120, 1080))  # keeps AC, Ethernet and AUX; Rx, REF and Tx are gone


def cut_off_left(im: Image.Image) -> Image.Image:
    return im.crop((1085, 0, 1920, 1080))  # keeps Rx, REF and Tx; the rest is gone


def compressed(im: Image.Image) -> Image.Image:
    buffer = io.BytesIO()
    im.save(buffer, "JPEG", quality=6)
    return Image.open(io.BytesIO(buffer.getvalue()))


# name, original, what is made worse, how, the ports it cuts out of the photo
HARD: list[tuple[str, str, str, Callable[[Image.Image], Image.Image], list[str]]] = [
    ("rack-05-slr5500-dark-ok.jpg", OK, "very dark", dark, []),
    ("rack-06-slr5500-dark-rx-on-ref.jpg", RX_ON_REF, "very dark", dark, []),
    ("rack-07-slr5500-cut-off-rx-on-ref.jpg", RX_ON_REF, "right side cut off", cut_off_right,
     RIGHT),
    ("rack-08-slr5500-cut-off-ok.jpg", OK, "left side cut off", cut_off_left, LEFT),
    ("rack-09-slr5500-tilted-rx-on-ref.jpg", RX_ON_REF, "camera tilted 18 degrees", tilted, []),
    ("rack-10-slr5500-tiny-rx-on-ref.jpg", RX_ON_REF, "only 480 x 270 pixels", tiny, []),
    ("rack-11-slr5500-washed-out-rx-empty.jpg", RX_EMPTY, "over-exposed, low contrast",
     washed_out, []),
    ("rack-12-slr5500-compressed-rx-empty.jpg", RX_EMPTY, "heavy JPEG compression", compressed,
     []),
    ("rack-13-slr5500-sideways-ok.jpg", OK, "turned 90 degrees", sideways, []),
]  # fmt: skip


def expected(original: str, cut_off: list[str]) -> dict[str, str]:
    """The verdict each port should get, from the original's faults and what is cut off."""
    verdicts = {}
    for port in PORTS:
        if original == BLURRY or port in cut_off:
            verdicts[port] = "need_clearer_photo"
        elif port in FAULTS[original]:
            verdicts[port] = "possible_mismatch"
        else:
            verdicts[port] = "match"
    return verdicts


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    HARDER.mkdir(exist_ok=True)
    photos = [
        {"file": name, "sha256": sha256(IMAGES / name), "model": "SLR5500", "shows": SHOWS[name],
         "expected": expected(name, [])}
        for name in (OK, RX_ON_REF, RX_EMPTY, BLURRY)
    ]  # fmt: skip
    for name, original, worse, change, cut_off in HARD:
        image = change(Image.open(IMAGES / original).convert("RGB"))
        path = HARDER / name
        image.save(path, "JPEG", quality=6 if change is compressed else 85)
        photos.append({
            "file": f"harder/{name}",
            "sha256": sha256(path),
            "model": "SLR5500",
            "shows": f"{SHOWS[original]}; {worse}",
            "madeFrom": original,
            "expected": expected(original, cut_off),
        })  # fmt: skip
    doc = {
        "about": (
            "Day 5: the rack test set. For each photo (path under data/images), the verdict "
            "each wiring-spec port should get. Made by data/scripts/harder_photos.py."
        ),
        "photos": photos,
    }
    out = DATA / "eval" / "rack_photos.json"
    out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(photos)} photos to {out.relative_to(DATA.parent)}")


if __name__ == "__main__":
    main()
