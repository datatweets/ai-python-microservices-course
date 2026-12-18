"""Lab 1.1: Python warm-up drills for C# engineers.

Six small functions. Each one practices a Python idea you'll use all day in this course.
Run only these tests with: make lab N=1
"""

from __future__ import annotations

import json  # noqa: F401 (used in a TODO)
from collections import Counter  # noqa: F401 (used in a TODO)
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class SiteConfigError(Exception):
    """A site config file is missing or is not valid JSON."""


# ---- Drill 1: strings, tuples and exceptions ----


def parse_firmware(version: str) -> tuple[int, int, int]:
    """Turn "R02.07.00" into (2, 7, 0). Raise ValueError for anything that isn't Rxx.yy.zz."""
    text = version.strip()
    parts = text.removeprefix("R").split(".")
    if not text.startswith("R") or len(parts) != 3:
        raise ValueError(f"Expected Rxx.yy.zz, got {version!r}")
    major, minor, patch = (int(part) for part in parts)
    return major, minor, patch


# ---- Drill 2: list comprehensions ----


def normalize_symptoms(raw: list[str]) -> list[str]:
    """Trim and lowercase each symptom, drop empty ones and repeats, keep the original order."""
    cleaned = [text.strip().lower() for text in raw if text.strip()]
    return list(dict.fromkeys(cleaned))


# ---- Drill 3: dictionaries ----


def count_by_severity(inspections: list[dict[str, Any]]) -> dict[str, int]:
    """Count inspections per "severity" value, e.g. {"high": 2, "low": 1}."""
    return dict(Counter(item["severity"] for item in inspections))


# ---- Drill 4: dataclasses and properties ----


@dataclass(frozen=True)
class Equipment:
    """A piece of rack equipment. frozen=True makes it immutable, like a C# record."""

    model: str
    serial_number: str
    firmware_version: str

    @property
    def is_legacy(self) -> bool:
        """True if the firmware major version is below 2 (a course rule: R01 units are old)."""
        major, _minor, _patch = parse_firmware(self.firmware_version)
        return major < 2


# ---- Drill 5: files and exception chaining ----


def load_site_config(path: Path) -> dict[str, Any]:
    """Read a JSON site config. Raise SiteConfigError with a helpful message if it fails."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SiteConfigError(f"No site config at {path}. Check the path.") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise SiteConfigError(f"{path} is not valid JSON: {exc.msg} (line {exc.lineno})") from exc


# ---- Drill 6: sorting with a key ----


def top_n(counts: dict[str, int], n: int) -> list[tuple[str, int]]:
    """Return the n biggest (name, count) pairs: highest count first, ties by name A-Z."""
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return ranked[:n]
