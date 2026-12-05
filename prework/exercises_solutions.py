"""Solutions to the pre-work exercises. Open this only after you have tried!

Run it to see every check pass:
    python prework/exercises_solutions.py
    uv run --no-project --python 3.12 python prework/exercises_solutions.py

There is more than one good answer to most exercises. If yours passes the
checks and reads clearly, it is a good answer. Comments mark the idea that
each solution practices.
"""

import sys
from dataclasses import dataclass
from enum import StrEnum

# ---------------------------------------------------------------------------
# Shared types (identical to exercises.py, except Inspection.summary)
# ---------------------------------------------------------------------------


class Severity(StrEnum):
    """How bad the problem looks to the technician."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


SEVERITY_RANK: dict[Severity, int] = {
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}


class UnknownSeverityError(ValueError):
    """Raised when a severity word is not low, medium, high or critical."""


@dataclass(frozen=True)
class Inspection:
    """One inspection sent by a field technician."""

    inspection_id: str
    site_id: str
    model: str
    severity: Severity
    symptoms: list[str]

    def summary(self) -> str:
        """Exercise 10: return a one-line summary."""
        count = len(self.symptoms)
        noun = "symptom" if count == 1 else "symptoms"  # conditional expression
        return f"{self.site_id} {self.model} [{self.severity}] {count} {noun}"


# ---------------------------------------------------------------------------
# Exercises 1-2: strings
# ---------------------------------------------------------------------------


def is_valid_site_id(text: str) -> bool:
    """Exercise 1: return True if text looks like "SITE-" plus exactly 4 digits."""
    # `and` stops at the first False, so text[5:] is only checked when it makes sense.
    return text.startswith("SITE-") and len(text) == 9 and text[5:].isdigit()


def mask_serial(serial: str) -> str:
    """Exercise 2: hide the middle of a serial number for log messages."""
    if len(serial) < 7:
        return serial
    hidden = "*" * (len(serial) - 6)  # string repetition
    return serial[:3] + hidden + serial[-3:]  # negative index counts from the end


# ---------------------------------------------------------------------------
# Exercises 3-4: firmware versions
# ---------------------------------------------------------------------------


def parse_version(text: str) -> tuple[int, int, int]:
    """Exercise 3: turn a firmware version string into a tuple of three ints."""
    cleaned = text.strip()
    if cleaned[:1] in ("v", "V"):  # [:1] is safe on an empty string; [0] is not
        cleaned = cleaned[1:]
    parts = cleaned.split(".")
    # isdigit() rejects "", "x" and "-1", so int() below can't surprise us.
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"expected a version like 4.2.1, got {text!r}")
    major, minor, patch = (int(part) for part in parts)  # unpacking
    return major, minor, patch


def is_newer(candidate: str, current: str) -> bool:
    """Exercise 4: return True if firmware `candidate` is strictly newer than `current`."""
    # Tuples compare item by item: (4, 10, 0) > (4, 9, 9). Strings would say "4.10.0" < "4.9.9".
    return parse_version(candidate) > parse_version(current)


# ---------------------------------------------------------------------------
# Exercises 5-9: collections
# ---------------------------------------------------------------------------


def clean_symptoms(raw: list[str]) -> list[str]:
    """Exercise 5: tidy the symptom list a technician typed on a phone."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw:
        text = " ".join(item.split())  # split() with no argument splits on any run of spaces
        key = text.lower()
        if text and key not in seen:  # an empty string is falsy
            seen.add(key)
            cleaned.append(text)
    return cleaned


def group_by_severity(inspections: list[Inspection]) -> dict[Severity, list[str]]:
    """Exercise 6: map each severity to the inspection IDs that have it."""
    groups: dict[Severity, list[str]] = {}
    for inspection in inspections:
        # setdefault returns the existing list, or stores and returns a new one.
        groups.setdefault(inspection.severity, []).append(inspection.inspection_id)
    return groups


def highest_severity(inspections: list[Inspection]) -> Severity | None:
    """Exercise 7: return the worst severity in the list, or None if it's empty."""
    if not inspections:
        return None
    worst = max(inspections, key=lambda i: SEVERITY_RANK[i.severity])  # key= ~ MaxBy
    return worst.severity


def sites_needing_visit(inspections: list[Inspection]) -> list[str]:
    """Exercise 8: return the sorted, unique site IDs with a high or critical inspection."""
    urgent = {Severity.HIGH, Severity.CRITICAL}
    return sorted({i.site_id for i in inspections if i.severity in urgent})  # set comprehension


def average_tx_power(readings: dict[str, list[float]]) -> dict[str, float]:
    """Exercise 9: average transmit power (dBm) per site, rounded to 1 decimal."""
    return {
        site: round(sum(values) / len(values), 1)
        for site, values in readings.items()
        if values  # skip empty lists, which would divide by zero
    }


# ---------------------------------------------------------------------------
# Exercises 11-12: enums and errors
# ---------------------------------------------------------------------------


def parse_severity(text: str) -> Severity:
    """Exercise 11: turn user text into a Severity, ignoring case and spaces."""
    try:
        return Severity(text.strip().lower())
    except ValueError as exc:
        valid = ", ".join(s.value for s in Severity)
        raise UnknownSeverityError(f"unknown severity {text!r}; use one of: {valid}") from exc


def split_versions(texts: list[str]) -> tuple[list[tuple[int, int, int]], list[str]]:
    """Exercise 12: separate good firmware versions from bad ones."""
    good: list[tuple[int, int, int]] = []
    bad: list[str] = []
    for text in texts:
        try:
            version = parse_version(text)
        except ValueError:
            bad.append(text)
        else:  # runs only when the try block raised nothing
            good.append(version)
    return good, bad


if __name__ == "__main__":
    # Reuse the checks from exercises.py, but point them at this module.
    from exercises import CHECKS, run_checks

    score = run_checks(sys.modules[__name__])
    sys.exit(0 if score == len(CHECKS) else 1)
