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
    # TODO(lab1.1): Drop the leading "R", split on "." and return three ints.
    # Raise ValueError if the text doesn't start with "R" or there aren't exactly three parts.
    # str.removeprefix("R") and str.split(".") are like C#'s string methods.
    # int("07") is 7, and int("x") raises ValueError by itself.
    # A tuple (a, b, c) is like a C# ValueTuple.
    raise NotImplementedError(
        "TODO(lab1.1): Drop the leading 'R', split on '.' and return three ints."
    )


# ---- Drill 2: list comprehensions ----


def normalize_symptoms(raw: list[str]) -> list[str]:
    """Trim and lowercase each symptom, drop empty ones and repeats, keep the original order."""
    # TODO(lab1.1): Trim, lowercase and dedupe the symptoms.
    # Drop blank entries and keep the first of each repeat, in the original order.
    # A list comprehension `[s.strip().lower() for s in raw]` is like LINQ's Select.
    # dict.fromkeys(items) keeps the first of each item, in order (an "ordered set").
    raise NotImplementedError("TODO(lab1.1): Trim, lowercase and dedupe the symptoms.")


# ---- Drill 3: dictionaries ----


def count_by_severity(inspections: list[dict[str, Any]]) -> dict[str, int]:
    """Count inspections per "severity" value, e.g. {"high": 2, "low": 1}."""
    # TODO(lab1.1): Count each "severity" value; return a plain dict.
    # collections.Counter does the counting for you.
    # In C# you'd write GroupBy(x => x.Severity).ToDictionary(g => g.Key, g => g.Count()).
    raise NotImplementedError("TODO(lab1.1): Count each 'severity' value; return a plain dict.")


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
        # TODO(lab1.1): Return True if the firmware major is below 2.
        # You can reuse parse_firmware(self.firmware_version) from Drill 1.
        raise NotImplementedError("TODO(lab1.1): Return True if the firmware major is below 2.")


# ---- Drill 5: files and exception chaining ----


def load_site_config(path: Path) -> dict[str, Any]:
    """Read a JSON site config. Raise SiteConfigError with a helpful message if it fails."""
    # TODO(lab1.1): Read the JSON file; wrap failures in SiteConfigError.
    # Catch FileNotFoundError and json.JSONDecodeError. Use `raise SiteConfigError(...) from exc`
    # so the original error is kept (like passing innerException in C#).
    raise NotImplementedError("TODO(lab1.1): Read the JSON file; wrap failures in SiteConfigError.")


# ---- Drill 6: sorting with a key ----


def top_n(counts: dict[str, int], n: int) -> list[tuple[str, int]]:
    """Return the n biggest (name, count) pairs: highest count first, ties by name A-Z."""
    # TODO(lab1.1): Sort by count (high to low), then name; keep n.
    # Sort counts.items(): each item is a (name, count) tuple.
    # sorted(items, key=lambda pair: (-pair[1], pair[0])) is like OrderByDescending().ThenBy().
    # Slicing [:n] is like Take(n).
    raise NotImplementedError("TODO(lab1.1): Sort by count (high to low), then name; keep n.")
