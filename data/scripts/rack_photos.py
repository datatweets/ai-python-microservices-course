"""Write the ground truth for the rack photos: data/images/labels.json and ports.json.

Run from the repo root:  python3 data/scripts/rack_photos.py
Standard library only. It reads the four JPEGs in data/images/ for their sha256.

Where the photos come from: each one was made with Google Gemini's image model from a
real photo of a Motorola MOTOTRBO SLR 5500 rear panel, so the connectors and their
printed labels (AC, 1, 2, AUX, Rx, REF, Tx) are the real ones. The cabling in each photo
was asked for on purpose (below). rack-04 was then blurred, darkened and given noise so
that its labels can't be read. They are training images, not photos of a real site.

labels.json  Day 4: the verdict a rack check should give, and the faults it should name.
ports.json   Day 5: what each photo shows at each rear-panel port, in the shape the vision
             model is asked for (app/models/connections.py). The fake port model answers
             from it. A cable's far end is null: it leaves the photo into the cable manager.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

IMAGES = Path(__file__).resolve().parent.parent / "images"
MODEL = "SLR5500"
SITE = "SITE-0042"

TX = {"cable": "thick black coax, N-type plug", "endA": "Tx", "endB": None}
RX = {"cable": "thin black coax, BNC plug", "endA": "Rx", "endB": None}
RX_ON_REF = {"cable": "thin black coax, BNC plug", "endA": "REF", "endB": None}
LAN = {"cable": "blue network cable", "endA": "Ethernet 1", "endB": None}
POWER = {"cable": "black power cord", "endA": "AC", "endB": None}

# file -> (what the photo shows, Day 4 verdict, Day 4 findings, Day 5 observations)
PHOTOS = {
    "rack-01-slr5500-ok.jpg": (
        "correct wiring: Tx, Rx, Ethernet 1 and AC cabled; REF, AUX and Ethernet 2 empty",
        "ok",
        [],
        {"cables": [TX, RX, LAN, POWER], "empty": ["REF", "AUX", "Ethernet 2"]},
    ),
    "rack-02-slr5500-rx-on-ref.jpg": (
        "the receive coax is on the REF jack; the Rx jack is empty",
        "miswired",
        [
            {
                "component": "Rx and REF jacks",
                "issue": "the receive coax is plugged into REF; the Rx jack is empty",
                "severity": "high",
            }
        ],
        {"cables": [TX, RX_ON_REF, LAN, POWER], "empty": ["Rx", "AUX", "Ethernet 2"]},
    ),
    "rack-03-slr5500-rx-empty.jpg": (
        "no receive coax: the Rx and REF jacks are both empty",
        "miswired",
        [
            {
                "component": "Rx jack",
                "issue": "nothing is plugged into Rx: the receive coax is missing",
                "severity": "high",
            }
        ],
        {"cables": [TX, LAN, POWER], "empty": ["Rx", "REF", "AUX", "Ethernet 2"]},
    ),
    "rack-04-slr5500-blurry.jpg": (
        "correct wiring, but the photo is blurred and dark: the labels can't be read",
        "cannot_tell",
        [],
        None,
    ),
}


def sha256(path: Path) -> str:
    """The photo's id: recordings and the fake models look it up by this."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    """Write labels.json and ports.json."""
    labels, ports = [], []
    for name, (shows, verdict, findings, seen) in PHOTOS.items():
        digest = sha256(IMAGES / name)
        labels.append({
            "file": name, "sha256": digest, "model": MODEL, "site": SITE, "shows": shows,
            "expected": {"verdict": verdict, "findings": findings},
        })
        observations = (
            {"photoReadable": True, "cables": seen["cables"], "emptyPorts": seen["empty"],
             "portBoxes": []}
            if seen else
            {"photoReadable": False, "cables": [], "emptyPorts": [], "portBoxes": []}
        )
        ports.append({"file": name, "sha256": digest, "model": MODEL, "observations": observations})
    about = ("Rack photos made with Google Gemini's image model from a real SLR 5500 rear panel "
             "(see data/scripts/rack_photos.py). expected = the ground truth for Day 4.")
    (IMAGES / "labels.json").write_text(
        json.dumps({"about": about, "images": labels}, indent=2) + "\n", encoding="utf-8"
    )
    about = ("Ground truth for the Day 5 capstone: what each photo shows at each rear-panel port, "
             "in the shape the vision model is asked for (app/models/connections.py). The fake "
             "port model answers from it. endB is null: the cable leaves the photo.")
    (IMAGES / "ports.json").write_text(
        json.dumps({"about": about, "images": ports}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote data/images/labels.json and ports.json: {len(PHOTOS)} photos")


if __name__ == "__main__":
    main()
