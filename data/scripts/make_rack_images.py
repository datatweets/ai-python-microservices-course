"""Draw the six rack photos in data/images/ and write data/images/labels.json.

    uv run --no-project --with pillow==13.0.0 python data/scripts/make_rack_images.py

Each image is a 1024 x 768 PNG "photo" of an equipment rack at a radio site, drawn with
Pillow (no real photos, no real products). Two racks are wired correctly, three have one
wiring fault each, and one is too blurry and dark to judge. labels.json holds the
expected verdict and findings (Class 4 evaluation, Class 5 tests).

The drawing is deterministic: the same Pillow version always writes the same bytes, so
the sha256 values in labels.json (and the recorded vision answers keyed by them) stay
valid. If you change a drawing, re-record the vision answers (trainer: `make record-multimodal`).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "images"
W, H = 1024, 768

WALL = (214, 212, 204)
RACK = (38, 40, 44)
RAIL = (70, 73, 78)
UNIT = (92, 98, 106)
PANEL_TEXT = (235, 235, 230)
PORT = (20, 20, 22)
TX_RED = (200, 40, 36)
RX_BLUE = (36, 92, 200)
FAN_BLACK = (15, 15, 15)
COPPER = (184, 115, 51)
GREEN = (40, 150, 60)
YELLOW = (235, 205, 40)


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Pillow's bundled font at this size (no system fonts, so every machine draws alike)."""
    return ImageFont.load_default(size=size)


@dataclass
class Rack:
    """What one picture shows. The faults switch one detail each."""

    name: str
    model: str  # "RX-200" or "PX-50"
    site: str
    swap_tx_rx: bool = False
    fan_unplugged: bool = False
    no_ground: bool = False
    blurry: bool = False
    findings: list[dict[str, str]] = field(default_factory=list)


def rail_holes(draw: ImageDraw.ImageDraw, x: int) -> None:
    """The square mounting holes down one rack rail."""
    draw.rectangle([x, 40, x + 28, 735], fill=RAIL)
    for y in range(52, 730, 22):
        draw.rectangle([x + 10, y, x + 18, y + 8], fill=RACK)


# Port labels are drawn last, on a dark backing, so a cable never hides one.
LABELS: list[tuple[int, int, str]] = []


def port(draw: ImageDraw.ImageDraw, x: int, y: int, label: str) -> tuple[int, int]:
    """An N-type RF port with its label underneath; returns the port's centre."""
    draw.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(170, 170, 160), outline=PORT, width=3)
    draw.ellipse([x - 6, y - 6, x + 6, y + 6], fill=PORT)
    LABELS.append((x, y + 30, label))
    return x, y


def draw_labels(draw: ImageDraw.ImageDraw) -> None:
    """Every port label, on top of the cables."""
    for x, y, label in LABELS:
        left, top, right, bottom = draw.textbbox((x, y), label, font=font(17), anchor="mm")
        draw.rectangle([left - 5, top - 3, right + 5, bottom + 3], fill=(45, 48, 54))
        draw.text((x, y), label, fill=PANEL_TEXT, font=font(17), anchor="mm")
    LABELS.clear()


def cable(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    color,
    tag: str,
    tags_at: tuple[float, ...] = (0.2, 0.8),
) -> None:
    """A thick coax jumper with a printed tag near each end (as real jumpers have)."""
    (x1, y1), (x2, y2) = start, end
    draw.line([(x1, y1), (x2, y2)], fill=color, width=11)
    for t in tags_at:
        tx, ty = int(x1 + (x2 - x1) * t), int(y1 + (y2 - y1) * t)
        draw.rounded_rectangle([tx - 24, ty - 13, tx + 24, ty + 13], radius=4, fill=(250, 250, 245))
        draw.text((tx, ty), tag, fill=color, font=font(17), anchor="mm")


def ground_lug(draw: ImageDraw.ImageDraw, x: int, y: int) -> tuple[int, int]:
    """The chassis ground stud, labelled GND."""
    draw.ellipse([x - 11, y - 11, x + 11, y + 11], fill=COPPER, outline=PORT, width=2)
    draw.text((x, y - 24), "GND", fill=PANEL_TEXT, font=font(15), anchor="mm")
    return x, y


def ground_strap(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int]) -> None:
    """A green/yellow striped ground strap from a chassis stud to the ground bar."""
    draw.line([start, end], fill=GREEN, width=12)
    (x1, y1), (x2, y2) = start, end
    steps = 9
    for i in range(steps):
        if i % 2:
            continue
        a = i / steps
        b = (i + 1) / steps
        draw.line(
            [(x1 + (x2 - x1) * a, y1 + (y2 - y1) * a), (x1 + (x2 - x1) * b, y1 + (y2 - y1) * b)],
            fill=YELLOW,
            width=12,
        )


def fan_connector(draw: ImageDraw.ImageDraw, x: int, y: int, unplugged: bool) -> None:
    """Fan header J7 next to the fan tray: plug seated (short straight lead), or plug out."""
    draw.text((x + 30, y - 32), "J7 FAN", fill=PANEL_TEXT, font=font(16), anchor="mm")
    # the fan tray the lead comes from, with two fan rotors
    tray = (x + 95, y - 24, x + 215, y + 24)
    draw.rectangle(tray, fill=(70, 74, 80), outline=PORT, width=2)
    for cx in (x + 125, x + 185):
        draw.ellipse([cx - 18, y - 18, cx + 18, y + 18], outline=(150, 155, 160), width=3)
        draw.line([(cx - 13, y - 13), (cx + 13, y + 13)], fill=(150, 155, 160), width=3)
        draw.line([(cx - 13, y + 13), (cx + 13, y - 13)], fill=(150, 155, 160), width=3)
    draw.text((x + 155, y + 36), "FAN TRAY", fill=PANEL_TEXT, font=font(14), anchor="mm")
    # the J7 socket
    draw.rectangle([x, y - 14, x + 60, y + 14], fill=(235, 235, 225), outline=PORT, width=2)
    if not unplugged:  # plug fully seated, lead runs straight into the tray
        draw.rectangle([x + 4, y - 11, x + 64, y + 11], fill=FAN_BLACK)
        draw.line([(x + 64, y), (x + 95, y)], fill=FAN_BLACK, width=7)
        return
    for pin in range(4):  # empty socket: the gold pins show
        px = x + 12 + pin * 12
        draw.rectangle([px, y - 5, px + 5, y + 5], fill=(212, 170, 40))
    # the plug lies below the socket, its lead drooping from the tray
    draw.rectangle([x + 6, y + 58, x + 66, y + 80], fill=FAN_BLACK)
    draw.line([(x + 95, y + 10), (x + 85, y + 60), (x + 66, y + 69)], fill=FAN_BLACK, width=7)


def unit_panel(draw: ImageDraw.ImageDraw, top: int, height: int, title: str) -> None:
    """One rack-mounted unit: grey front panel with a name plate."""
    draw.rectangle([250, top, 774, top + height], fill=UNIT, outline=(30, 30, 30), width=3)
    draw.rectangle([262, top + 8, 520, top + 34], fill=(60, 64, 70))
    draw.text((270, top + 21), title, fill=PANEL_TEXT, font=font(18), anchor="lm")


def draw_rx200(draw: ImageDraw.ImageDraw, rack: Rack, bar_x: int) -> None:
    """Duplexer on top, RX-200 transceiver below, jumpers TX and RX between them."""
    unit_panel(draw, 110, 120, "DUPLEXER DX-2")
    dup_tx = port(draw, 340, 175, "TX IN")
    port(draw, 520, 175, "ANT")
    dup_rx = port(draw, 690, 175, "RX OUT")
    unit_panel(draw, 330, 200, "NORTHWIND RX-200")
    for i, color in enumerate([(60, 200, 80), (60, 200, 80), (60, 200, 80)]):
        cx = 300 + i * 36
        draw.ellipse([cx - 8, 400, cx + 8, 416], fill=color)
    draw.text((336, 432), "PWR  TX  FAN", fill=PANEL_TEXT, font=font(14), anchor="mm")
    trx_tx = port(draw, 470, 400, "TX OUT")
    trx_rx = port(draw, 640, 400, "RX IN")
    if rack.swap_tx_rx:  # the TX jumper lands on RX OUT and the RX jumper on TX IN
        cable(draw, trx_tx, dup_rx, TX_RED, "TX")
        cable(draw, trx_rx, dup_tx, RX_BLUE, "RX")
    else:
        cable(draw, trx_tx, dup_tx, TX_RED, "TX")
        cable(draw, trx_rx, dup_rx, RX_BLUE, "RX")
    fan_connector(draw, 300, 490, rack.fan_unplugged)
    lug = ground_lug(draw, 740, 500)
    if not rack.no_ground:
        ground_strap(draw, lug, (bar_x + 12, 560))


def draw_px50(draw: ImageDraw.ImageDraw, rack: Rack, bar_x: int) -> None:
    """PX-50 amplifier shelf with four modules, its RF jumpers, fan tray and ground."""
    unit_panel(draw, 110, 120, "DUPLEXER DX-2")
    dup_tx = port(draw, 690, 175, "TX IN")
    port(draw, 520, 175, "ANT")
    unit_panel(draw, 300, 260, "NORTHWIND PX-50 PA SHELF")
    for i in range(4):
        left = 270 + i * 98
        draw.rectangle([left, 350, left + 86, 450], fill=(110, 116, 124), outline=PORT, width=2)
        draw.text((left + 43, 368), f"MOD {i + 1}", fill=PANEL_TEXT, font=font(15), anchor="mm")
        draw.ellipse([left + 35, 420, left + 51, 436], fill=(60, 200, 80))
    alarm = (220, 40, 40) if rack.fan_unplugged else (60, 200, 80)
    draw.ellipse([552, 497, 568, 513], fill=alarm)
    draw.text((560, 526), "FAN", fill=PANEL_TEXT, font=font(14), anchor="mm")
    rf_out = port(draw, 720, 380, "RF OUT")
    rf_in = port(draw, 720, 470, "RF IN")
    cable(draw, rf_out, dup_tx, TX_RED, "TX", tags_at=(0.25, 0.6))
    draw.line([rf_in, (720, 600), (700, 720)], fill=TX_RED, width=11)  # from the radio below
    fan_connector(draw, 290, 520, rack.fan_unplugged)
    lug = ground_lug(draw, 640, 540)
    if not rack.no_ground:
        ground_strap(draw, lug, (bar_x + 12, 600))


def draw_rack(rack: Rack) -> Image.Image:
    """The whole picture: wall, rack frame, rails, ground bar, units and a site label."""
    image = Image.new("RGB", (W, H), WALL)
    draw = ImageDraw.Draw(image)
    draw.rectangle([200, 20, 824, 748], fill=RACK)
    rail_holes(draw, 214)
    rail_holes(draw, 782)
    bar_x = 840  # the copper ground bar runs down the right side of the rack
    draw.rectangle([bar_x, 60, bar_x + 24, 720], fill=COPPER, outline=PORT, width=2)
    draw.text((bar_x + 34, 44), "GND BAR", fill=(30, 30, 30), font=font(15), anchor="mm")
    draw.rectangle([24, 30, 184, 96], fill=(250, 250, 245), outline=(30, 30, 30), width=2)
    draw.text((104, 52), rack.site, fill=(30, 30, 30), font=font(18), anchor="mm")
    draw.text((104, 76), rack.model, fill=(30, 30, 30), font=font(18), anchor="mm")
    if rack.model == "RX-200":
        draw_rx200(draw, rack, bar_x)
    else:
        draw_px50(draw, rack, bar_x)
    draw_labels(draw)
    if rack.blurry:  # an out-of-focus, under-exposed phone photo
        image = image.filter(ImageFilter.GaussianBlur(radius=11))
        image = ImageEnhance.Brightness(image).enhance(0.38)
        image = ImageEnhance.Contrast(image).enhance(0.55)
    return image


RACKS = [
    Rack("rack-01-rx200-ok.png", "RX-200", "SITE-0042"),
    Rack("rack-02-px50-ok.png", "PX-50", "SITE-0017"),
    Rack(
        "rack-03-rx200-txrx-swapped.png",
        "RX-200",
        "SITE-0042",
        swap_tx_rx=True,
        findings=[
            {
                "component": "TX/RX jumpers",
                "issue": "TX OUT is cabled to the duplexer RX OUT and RX IN to TX IN (swapped)",
                "severity": "high",
            }
        ],
    ),
    Rack(
        "rack-04-px50-fan-unplugged.png",
        "PX-50",
        "SITE-0017",
        fan_unplugged=True,
        findings=[
            {
                "component": "fan connector J7",
                "issue": "the fan lead is hanging loose; J7 is empty",
                "severity": "high",
            }
        ],
    ),
    Rack(
        "rack-05-rx200-no-ground.png",
        "RX-200",
        "SITE-0063",
        no_ground=True,
        findings=[
            {
                "component": "ground strap",
                "issue": "no strap between the chassis GND stud and the rack ground bar",
                "severity": "medium",
            }
        ],
    ),
    Rack("rack-06-px50-blurry.png", "PX-50", "SITE-0081", blurry=True),
]


def expected_verdict(rack: Rack) -> str:
    """ok, miswired or cannot_tell: what a careful human would say about the picture."""
    if rack.blurry:
        return "cannot_tell"
    return "miswired" if rack.findings else "ok"


def main() -> None:
    """Draw every rack and write labels.json next to the images."""
    OUT.mkdir(parents=True, exist_ok=True)
    labels = []
    for rack in RACKS:
        path = OUT / rack.name
        draw_rack(rack).save(path, format="PNG", optimize=False)
        data = path.read_bytes()
        labels.append(
            {
                "file": rack.name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "model": rack.model,
                "site": rack.site,
                "expected": {
                    "verdict": expected_verdict(rack),
                    "findings": rack.findings,
                },
            }
        )
        print(f"wrote {path.name} ({len(data)} bytes)")
    doc = {
        "about": "Synthetic rack photos drawn by data/scripts/make_rack_images.py. "
        "expected = the ground truth for Class 4 evaluation and Class 5 tests.",
        "size": [W, H],
        "images": labels,
    }
    (OUT / "labels.json").write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote labels.json ({len(labels)} images)")


if __name__ == "__main__":
    main()
