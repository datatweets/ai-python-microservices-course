"""Pre-work exercises: twelve small functions from the Field Diagnosis Assistant.

How to use this file
--------------------
1. Read an exercise's docstring. Replace its `raise NotImplementedError(...)`
   line with your code.
2. Run the checks from the repo root:
       python prework/exercises.py                                    (Dev Container)
       uv run --no-project --python 3.12 python prework/exercises.py  (anywhere else)
3. Each exercise prints ✔ or ✘ with a hint. Fix one ✘ at a time.

Open `exercises_solutions.py` only after you have tried. Each exercise names the
pre-work lesson that teaches what you need. Only the standard library is used.
"""

import sys
from dataclasses import dataclass
from enum import StrEnum
from types import ModuleType
from typing import Any

# ---------------------------------------------------------------------------
# Shared types. These are given: read them, but don't edit them.
# ---------------------------------------------------------------------------


class Severity(StrEnum):
    """How bad the problem looks to the technician."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# Higher number = worse. Use this instead of comparing severities directly.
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
        """Exercise 10 (lesson 04): return a one-line summary.

        Format: "<site_id> <model> [<severity>] <n> symptoms"
            "SITE-0042 RX-200 [high] 2 symptoms"
        Use "1 symptom" (singular) when there is exactly one.
        """
        raise NotImplementedError("Exercise 10: write Inspection.summary")


# ---------------------------------------------------------------------------
# Exercises 1-2: strings (lesson 02)
# ---------------------------------------------------------------------------


def is_valid_site_id(text: str) -> bool:
    """Exercise 1: return True if text looks like "SITE-" plus exactly 4 digits.

    "SITE-0042" -> True     "SITE-42" -> False     "site-0042" -> False
    "SITE-00a2" -> False    "SITE-00042" -> False
    Hint: str.startswith, len() and str.isdigit() are enough.
    """
    raise NotImplementedError("Exercise 1: write is_valid_site_id")


def mask_serial(serial: str) -> str:
    """Exercise 2: hide the middle of a serial number for log messages.

    Keep the first 3 and last 3 characters. Replace each one in between with "*".
    "NW-7Q2K9P4M" -> "NW-*****P4M"
    Serials shorter than 7 characters come back unchanged.
    Hint: slicing (serial[:3], serial[-3:]) and "*" * n.
    """
    raise NotImplementedError("Exercise 2: write mask_serial")


# ---------------------------------------------------------------------------
# Exercises 3-4: firmware versions (lessons 02, 03 and 05)
# ---------------------------------------------------------------------------


def parse_version(text: str) -> tuple[int, int, int]:
    """Exercise 3: turn a firmware version string into a tuple of three ints.

    "4.2.1" -> (4, 2, 1)     "  v4.10.0 " -> (4, 10, 0)     "V1.0.0" -> (1, 0, 0)
    Strip surrounding spaces and one leading "v" or "V".
    Raise ValueError if there aren't exactly 3 parts, or a part isn't all digits
    ("4.2", "4.x.1", "4.-1.0" and "" all raise).
    """
    raise NotImplementedError("Exercise 3: write parse_version")


def is_newer(candidate: str, current: str) -> bool:
    """Exercise 4: return True if firmware `candidate` is strictly newer than `current`.

    is_newer("4.10.0", "4.9.9") -> True    (string comparison gets this wrong!)
    is_newer("4.2.1", "4.2.1") -> False
    Hint: use parse_version and compare the tuples.
    """
    raise NotImplementedError("Exercise 4: write is_newer")


# ---------------------------------------------------------------------------
# Exercises 5-9: collections (lesson 03)
# ---------------------------------------------------------------------------


def clean_symptoms(raw: list[str]) -> list[str]:
    """Exercise 5: tidy the symptom list a technician typed on a phone.

    - strip spaces at both ends and turn runs of inner spaces into one space
    - drop entries that end up empty
    - drop duplicates, ignoring case; keep the first spelling and the order
    ["  PA fan alarm", "pa fan   alarm", "", "Tx power low "] -> ["PA fan alarm", "Tx power low"]
    Hint: " ".join(text.split()) normalizes spaces. A set remembers what you've seen.
    """
    raise NotImplementedError("Exercise 5: write clean_symptoms")


def group_by_severity(inspections: list[Inspection]) -> dict[Severity, list[str]]:
    """Exercise 6: map each severity to the inspection IDs that have it.

    Keep the input order inside each list. Only include severities that appear.
    {Severity.HIGH: ["insp-1", "insp-3"], Severity.LOW: ["insp-2"]}
    Hint: dict.setdefault(key, []).append(...) or collections.defaultdict(list).
    """
    raise NotImplementedError("Exercise 6: write group_by_severity")


def highest_severity(inspections: list[Inspection]) -> Severity | None:
    """Exercise 7: return the worst severity in the list, or None if it's empty.

    Careful: Severity values are strings, so max() on them compares
    alphabetically ("medium" > "critical"). Use SEVERITY_RANK as the key.
    """
    raise NotImplementedError("Exercise 7: write highest_severity")


def sites_needing_visit(inspections: list[Inspection]) -> list[str]:
    """Exercise 8: return the sorted, unique site IDs with a high or critical inspection.

    Hint: a set comprehension with an `if`, then sorted().
    """
    raise NotImplementedError("Exercise 8: write sites_needing_visit")


def average_tx_power(readings: dict[str, list[float]]) -> dict[str, float]:
    """Exercise 9: average transmit power (dBm) per site, rounded to 1 decimal.

    {"SITE-0042": [40.0, 41.0, 41.5], "SITE-0017": []} -> {"SITE-0042": 40.8}
    Skip sites with no readings. Hint: a dict comprehension, sum(), len(), round().
    """
    raise NotImplementedError("Exercise 9: write average_tx_power")


# Exercise 10 is Inspection.summary, near the top of the file.

# ---------------------------------------------------------------------------
# Exercises 11-12: enums and errors (lessons 04 and 05)
# ---------------------------------------------------------------------------


def parse_severity(text: str) -> Severity:
    """Exercise 11: turn user text into a Severity, ignoring case and spaces.

    " High " -> Severity.HIGH
    For an unknown word, raise UnknownSeverityError with a message that lists the
    valid words. Chain it to the original error with `raise ... from ...`.
    Hint: Severity("high") works; Severity("urgent") raises ValueError.
    """
    raise NotImplementedError("Exercise 11: write parse_severity")


def split_versions(texts: list[str]) -> tuple[list[tuple[int, int, int]], list[str]]:
    """Exercise 12: separate good firmware versions from bad ones.

    Return (parsed_good_versions, bad_raw_strings), both in input order.
    ["4.2.1", "banana", "v3.0.0"] -> ([(4, 2, 1), (3, 0, 0)], ["banana"])
    Hint: call parse_version inside try/except ValueError/else.
    """
    raise NotImplementedError("Exercise 12: write split_versions")


# ===========================================================================
# Checks. You don't need to read below this line, but you're welcome to.
# ===========================================================================


def _expect(actual: Any, expected: Any, call: str) -> None:
    """Fail with a message that shows the call, the result and the expected value."""
    if actual != expected:
        raise AssertionError(f"{call} returned {actual!r}, expected {expected!r}")


def _expect_raises(error: type[Exception], func: Any, *args: Any) -> Exception:
    """Fail unless func(*args) raises `error`; return the raised exception."""
    call = f"{func.__name__}({', '.join(repr(a) for a in args)})"
    try:
        result = func(*args)
    except error as exc:
        return exc
    raise AssertionError(f"{call} returned {result!r}, expected it to raise {error.__name__}")


def _sample(ns: ModuleType) -> list[Any]:
    """Build four inspections using the module's own Inspection and Severity."""
    sev, make = ns.Severity, ns.Inspection
    return [
        make("insp-1", "SITE-0042", "RX-200", sev.HIGH, ["PA fan alarm", "Tx power low"]),
        make("insp-2", "SITE-0017", "PX-50", sev.LOW, ["Door sensor open"]),
        make("insp-3", "SITE-0042", "RX-300", sev.MEDIUM, ["VSWR high"]),
        make("insp-4", "SITE-0005", "RX-200", sev.CRITICAL, ["Smoke near PSU"]),
    ]


def check_1(ns: ModuleType) -> None:
    cases = {
        "SITE-0042": True,
        "SITE-9999": True,
        "SITE-42": False,
        "site-0042": False,
        "SITE-00a2": False,
        "SITE-00042": False,
        "TECH-0007": False,
        "": False,
    }
    for text, expected in cases.items():
        _expect(ns.is_valid_site_id(text), expected, f"is_valid_site_id({text!r})")


def check_2(ns: ModuleType) -> None:
    cases = {
        "NW-7Q2K9P4M": "NW-*****P4M",
        "NW-ABCDEFGH": "NW-*****FGH",
        "AB-1234": "AB-*234",
        "NW-1": "NW-1",
        "": "",
    }
    for serial, expected in cases.items():
        _expect(ns.mask_serial(serial), expected, f"mask_serial({serial!r})")


def check_3(ns: ModuleType) -> None:
    cases = {"4.2.1": (4, 2, 1), "  v4.10.0 ": (4, 10, 0), "V1.0.0": (1, 0, 0)}
    for text, expected in cases.items():
        _expect(ns.parse_version(text), expected, f"parse_version({text!r})")
    for bad in ["4.2", "4.x.1", "4.-1.0", "", "4.2.1.0", "vv4.2.1"]:
        _expect_raises(ValueError, ns.parse_version, bad)


def check_4(ns: ModuleType) -> None:
    cases = [
        ("4.10.0", "4.9.9", True),
        ("4.2.1", "4.2.1", False),
        ("4.2.0", "4.2.1", False),
        ("v5.0.0", "4.99.99", True),
    ]
    for candidate, current, expected in cases:
        _expect(ns.is_newer(candidate, current), expected, f"is_newer({candidate!r}, {current!r})")


def check_5(ns: ModuleType) -> None:
    raw = ["  PA fan alarm", "pa fan   alarm", "", "Tx power low ", "   ", "TX POWER LOW"]
    _expect(ns.clean_symptoms(raw), ["PA fan alarm", "Tx power low"], "clean_symptoms(...)")
    _expect(ns.clean_symptoms([]), [], "clean_symptoms([])")
    original = ["  VSWR high "]
    ns.clean_symptoms(original)
    _expect(original, ["  VSWR high "], "the input list after clean_symptoms (don't change it)")


def check_6(ns: ModuleType) -> None:
    sev = ns.Severity
    expected = {
        sev.HIGH: ["insp-1"],
        sev.LOW: ["insp-2"],
        sev.MEDIUM: ["insp-3"],
        sev.CRITICAL: ["insp-4"],
    }
    inspections = _sample(ns)
    _expect(ns.group_by_severity(inspections), expected, "group_by_severity(sample)")
    twice = inspections + [inspections[0]]
    _expect(
        ns.group_by_severity(twice)[sev.HIGH],
        ["insp-1", "insp-1"],
        "group_by_severity(sample + [insp-1])[HIGH]",
    )
    _expect(ns.group_by_severity([]), {}, "group_by_severity([])")


def check_7(ns: ModuleType) -> None:
    inspections = _sample(ns)
    _expect(ns.highest_severity(inspections), ns.Severity.CRITICAL, "highest_severity(sample)")
    _expect(
        ns.highest_severity(inspections[:3]),
        ns.Severity.HIGH,
        "highest_severity(sample without the critical one)",
    )
    _expect(ns.highest_severity([]), None, "highest_severity([])")


def check_8(ns: ModuleType) -> None:
    _expect(
        ns.sites_needing_visit(_sample(ns)),
        ["SITE-0005", "SITE-0042"],
        "sites_needing_visit(sample)",
    )
    _expect(ns.sites_needing_visit(_sample(ns)[1:3]), [], "sites_needing_visit(low and medium)")


def check_9(ns: ModuleType) -> None:
    readings = {"SITE-0042": [40.0, 41.0, 41.5], "SITE-0017": [], "SITE-0005": [38.4]}
    _expect(
        ns.average_tx_power(readings),
        {"SITE-0042": 40.8, "SITE-0005": 38.4},
        "average_tx_power(...)",
    )


def check_10(ns: ModuleType) -> None:
    first, second = _sample(ns)[:2]
    _expect(first.summary(), "SITE-0042 RX-200 [high] 2 symptoms", "insp-1.summary()")
    _expect(second.summary(), "SITE-0017 PX-50 [low] 1 symptom", "insp-2.summary()")


def check_11(ns: ModuleType) -> None:
    for text, expected in {
        " High ": ns.Severity.HIGH,
        "critical": ns.Severity.CRITICAL,
        "LOW": ns.Severity.LOW,
    }.items():
        _expect(ns.parse_severity(text), expected, f"parse_severity({text!r})")
    exc = _expect_raises(ns.UnknownSeverityError, ns.parse_severity, "urgent")
    if "medium" not in str(exc):
        raise AssertionError("the UnknownSeverityError message should list the valid words")
    if not isinstance(exc.__cause__, ValueError):
        raise AssertionError("chain the error: use `raise UnknownSeverityError(...) from exc`")


def check_12(ns: ModuleType) -> None:
    texts = ["4.2.1", "banana", "v3.0.0", "4.2"]
    _expect(
        ns.split_versions(texts),
        ([(4, 2, 1), (3, 0, 0)], ["banana", "4.2"]),
        f"split_versions({texts!r})",
    )
    _expect(ns.split_versions([]), ([], []), "split_versions([])")


CHECKS = [
    ("1  is_valid_site_id", check_1),
    ("2  mask_serial", check_2),
    ("3  parse_version", check_3),
    ("4  is_newer", check_4),
    ("5  clean_symptoms", check_5),
    ("6  group_by_severity", check_6),
    ("7  highest_severity", check_7),
    ("8  sites_needing_visit", check_8),
    ("9  average_tx_power", check_9),
    ("10 Inspection.summary", check_10),
    ("11 parse_severity", check_11),
    ("12 split_versions", check_12),
]


def run_checks(ns: ModuleType) -> int:
    """Run every check against the module `ns`, print ✔/✘ lines, return the number passed."""
    passed = 0
    for name, check in CHECKS:
        try:
            check(ns)
        except NotImplementedError as exc:
            print(f"✘ {name}: not done yet ({exc})")
        except AssertionError as exc:
            print(f"✘ {name}: {exc}")
        except Exception as exc:  # show any crash as a hint, not a traceback
            print(f"✘ {name}: crashed with {type(exc).__name__}: {exc}")
        else:
            print(f"✔ {name}")
            passed += 1
    print(f"\nScore: {passed}/{len(CHECKS)}")
    if passed == len(CHECKS):
        print("All done. Compare your answers with exercises_solutions.py.")
    return passed


if __name__ == "__main__":
    score = run_checks(sys.modules[__name__])
    sys.exit(0 if score == len(CHECKS) else 1)
