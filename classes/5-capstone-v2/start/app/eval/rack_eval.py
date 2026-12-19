"""Lab 5.4: how good is the rack check? `make rack-eval` (LLM=gemini: on the live model).

data/eval/rack_photos.json is the test set: 13 photos of SLR 5500 rear panels, and for
each one the verdict every port should get. Four are the rehearsal photos; nine are
harder versions of them (too dark, tilted, cut off, tiny ...), the way real site photos
go wrong. This runs the same steps as POST /verify-rack on every photo, then scores
every port check:

    right          the verdict the label says
    safe           "need_clearer_photo" instead: it asks again, never misleads
    false_alarm    "possible_mismatch" on a port that's fine: a technician checks for nothing
    missed_fault   "match" on a port that isn't: the fault goes unnoticed (the dangerous one)

Recorded mode (the default) replays real Gemini observations: free, the same every run.
LLM=gemini asks the live model: about 2 cents for the 13 photos, and it can differ.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from app.config import Settings
from app.models.connections import ConnectionVerdict
from app.paths import find_data_dir
from app.services.connections import build_port_model, check_every_port, look_at_rack
from app.services.multimodal import VisionModel
from app.services.usage import spent_so_far
from app.services.vision import prepare_image
from app.services.wiring import WiringSpec, load_wiring_specs

Outcome = Literal["right", "safe", "false_alarm", "missed_fault"]
OUTCOMES: tuple[Outcome, ...] = ("right", "safe", "false_alarm", "missed_fault")


def score(expected: ConnectionVerdict, got: ConnectionVerdict) -> Outcome:
    """How one port check went: right, safe, false_alarm or missed_fault."""
    # TODO(lab5.4): Score one port check.
    # The same verdict as expected? "right". Otherwise it depends on what the check said:
    # "need_clearer_photo" -> "safe", "possible_mismatch" -> "false_alarm",
    # "match" -> "missed_fault" (it said the port is fine, and it isn't, or it can't know).
    raise NotImplementedError("TODO(lab5.4): Score one port check.")


@dataclass
class PortResult:
    """One port of one photo: what the label says, what the check said, and the score."""

    port: str
    expected: ConnectionVerdict
    got: ConnectionVerdict
    outcome: Outcome


@dataclass
class PhotoResult:
    """One photo of the test set, checked."""

    file: str
    shows: str
    ports: list[PortResult]
    warnings: list[str] = field(default_factory=list)

    def count(self, outcome: Outcome) -> int:
        return sum(port.outcome == outcome for port in self.ports)


def load_rack_photos(data_dir: Path) -> list[dict[str, Any]]:
    """The test set: data/eval/rack_photos.json."""
    doc = json.loads((data_dir / "eval" / "rack_photos.json").read_text(encoding="utf-8"))
    return doc["photos"]


def check_photo(
    row: dict[str, Any], data_dir: Path, llm: VisionModel, spec: WiringSpec, settings: Settings
) -> PhotoResult:
    """Check one photo the way POST /verify-rack does, and score every port."""
    img = prepare_image((data_dir / "images" / row["file"]).read_bytes(), settings.image_max_side)
    observations, reply = look_at_rack(img, llm, spec, settings)
    ports = []
    for check in check_every_port(spec, observations, img):
        expected = row["expected"][check.port]
        outcome = score(expected, check.verdict)
        ports.append(PortResult(check.port, expected, check.verdict, outcome))
    return PhotoResult(row["file"], row["shows"], ports, reply.warnings)


def evaluate(settings: Settings, only: Sequence[str] = ()) -> list[PhotoResult]:
    """Check every photo of the test set (or those whose name contains one of `only`)."""
    data_dir = find_data_dir(settings)
    spec = load_wiring_specs(data_dir)["SLR5500"]
    llm = build_port_model(settings)
    rows = load_rack_photos(data_dir)
    if only:
        rows = [row for row in rows if any(part in row["file"] for part in only)]
    return [check_photo(row, data_dir, llm, spec, settings) for row in rows]


def totals(results: Sequence[PhotoResult]) -> Counter[Outcome]:
    """How many port checks ended in each outcome, over all photos."""
    counts: Counter[Outcome] = Counter()
    for photo in results:
        counts.update(port.outcome for port in photo.ports)
    return counts


def print_report(results: Sequence[PhotoResult], provider: str) -> None:
    """One line per photo, the totals, then the port checks to worry about."""
    checks = sum(len(photo.ports) for photo in results)
    print(f"Rack test set: {len(results)} photos, {checks} port checks, on {provider}\n")
    print(f"{'photo':<46}{'right':>6}{'safe':>6}{'false alarm':>13}{'missed fault':>14}")
    for photo in results:
        name = photo.file.removeprefix("harder/").removesuffix(".jpg")
        flag = "  ✘" if photo.count("missed_fault") else ""
        print(
            f"{name:<46}{photo.count('right'):>6}{photo.count('safe'):>6}"
            f"{photo.count('false_alarm'):>13}{photo.count('missed_fault'):>14}{flag}"
        )
    counts = totals(results)
    print(
        f"\nTotal: {counts['right']} right, {counts['safe']} safe, "
        f"{counts['false_alarm']} false alarms, {counts['missed_fault']} missed faults "
        f"(of {checks})"
    )
    for outcome, title in (("missed_fault", "Missed faults"), ("false_alarm", "False alarms")):
        lines = [
            f"  {photo.file}: {port.port} (expected {port.expected}, got {port.got})"
            for photo in results
            for port in photo.ports
            if port.outcome == outcome
        ]
        if lines:
            print(f"\n{title}:")
            print("\n".join(lines))
    usd, calls = spent_so_far()
    if calls:
        print(f"\nLive cost: ${usd:.4f} for {calls} calls")


def main(argv: list[str] | None = None) -> int:
    """Run the test set; recorded unless FIELDASSIST_LLM_PROVIDER says otherwise."""
    parser = argparse.ArgumentParser(description="Evaluate the rack check on the test set.")
    parser.add_argument("only", nargs="*", help="only photos whose name contains this text")
    args = parser.parse_args(argv)
    settings = Settings()
    if settings.llm_provider == "gemini" and settings.google_api_key is None:
        print("✘ LLM=gemini needs the key in .env: FIELDASSIST_GOOGLE_API_KEY=...")
        return 1
    print_report(evaluate(settings, args.only), settings.llm_provider)
    return 0


if __name__ == "__main__":
    sys.exit(main())
