"""Redaction: remove secrets and personal data before anything is embedded.

Why before embedding? A vector index is a copy of your text that is hard to audit and
hard to delete from. Anything you embed can come back in a search result or an LLM
answer. So: flatten with an allowlist (keep only the columns we need, see flatten.py),
then run this denylist over the free text that is left (notes, log lines).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

# The placeholder for each kind of data, e.g. "[EMAIL]". Search results show these tags.
EMAIL, PHONE, IP, SECRET, ADDRESS, NAME = "EMAIL", "PHONE", "IP", "SECRET", "ADDRESS", "NAME"


class RedactionResult(BaseModel):
    """The cleaned text, plus how many items of each kind were removed."""

    model_config = ConfigDict(frozen=True)

    text: str
    counts: dict[str, int] = {}

    @property
    def total(self) -> int:
        """How many items were redacted in total."""
        return sum(self.counts.values())


Rule = tuple[str, re.Pattern[str], str]  # (tag, pattern, replacement)


@lru_cache
def redaction_patterns() -> tuple[Rule, ...]:
    """The denylist, in the order it runs: (tag, compiled regex, replacement text)."""
    return (
        (
            SECRET,
            re.compile(r"(?i)\b(?P<key>password|passwd|pwd)\s*[:=]\s*\S+"),
            r"\g<key>: [SECRET]",
        ),
        (SECRET, re.compile(r"(?i)\b(?P<key>snmp community)\s*[:=]\s*\S+"), r"\g<key>: [SECRET]"),
        (
            SECRET,
            re.compile(r"(?i)\b(?P<key>api[_-]?key|token|secret)\s*[:=]\s*\S+"),
            r"\g<key>=[SECRET]",
        ),
        (SECRET, re.compile(r"\bnwk_(?:live|test)_[A-Za-z0-9]{16,}\b"), "[SECRET]"),
        (EMAIL, re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "[EMAIL]"),
        (
            IP,
            re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"),
            "[IP]",
        ),
        (
            PHONE,
            re.compile(r"(?:\+1[ .-]?)?(?:\(\d{3}\)|\b\d{3})[ .-]?\d{3}[ .-]\d{4}\b"),
            "[PHONE]",
        ),
        (
            ADDRESS,
            re.compile(r"\b\d{1,5} (?:[A-Z][a-z]+ )+(?:Road|Street|Avenue|Lane|Drive|Way)\b"),
            "[ADDRESS]",
        ),
    )


def redact(text: str, known_names: Iterable[str] = ()) -> RedactionResult:
    """Replace secrets, emails, IPs, phones, addresses and known names with [TAG] placeholders."""
    counts: dict[str, int] = {}
    for tag, pattern, replacement in redaction_patterns():
        text, found = pattern.subn(replacement, text)
        if found:
            counts[tag] = counts.get(tag, 0) + found
    names = sorted({name.strip() for name in known_names if name.strip()}, key=len, reverse=True)
    if names:
        alternatives = "|".join(re.escape(name) for name in names)
        name_pattern = re.compile(rf"\b(?:{alternatives})\b", re.IGNORECASE)
        text, found = name_pattern.subn(f"[{NAME}]", text)
        if found:
            counts[NAME] = found
    return RedactionResult(text=text, counts=counts)


def add_counts(total: dict[str, int], more: dict[str, int]) -> None:
    """Add one result's counts into a running total (used for the `make index` report)."""
    for tag, count in more.items():
        total[tag] = total.get(tag, 0) + count
