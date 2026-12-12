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
    # TODO(lab2.1): Return the redaction rules.
    # Each rule is a (tag, re.compile(...), replacement) tuple.
    # Order matters: secrets first, then emails, IP addresses, phone numbers, street addresses.
    # Secrets keep their label so the note still reads well: "password: [SECRET]".
    #   named group: r"(?i)\b(?P<key>password|passwd|pwd)\s*[:=]\s*\S+" -> r"\g<key>: [SECRET]"
    #   the same idea for "SNMP community: ..." -> "SNMP community: [SECRET]", and for
    #   api_key / api-key / token / secret, which keep the label with "=": "token=[SECRET]".
    #   Bare keys look like fdx_live_ + 16 or more letters/digits -> "[SECRET]".
    # Emails -> "[EMAIL]" (you write this pattern too).
    # These three are given; each replaces the whole match with its tag, e.g. "[IP]":
    #   IP (four numbers 0-255; firmware "R02.07.00" has three parts, so it survives):
    #     r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
    #   PHONE ((212) 555-0142, 212-555-0142, +1 415 555 0117):
    #     r"(?:\+1[ .-]?)?(?:\(\d{3}\)|\b\d{3})[ .-]?\d{3}[ .-]\d{4}\b"
    #   ADDRESS ("1450 Quarry Road"):
    #     r"\b\d{1,5} (?:[A-Z][a-z]+ )+(?:Road|Street|Avenue|Lane|Drive|Way)\b"
    raise NotImplementedError("TODO(lab2.1): Return the redaction rules.")


def redact(text: str, known_names: Iterable[str] = ()) -> RedactionResult:
    """Replace secrets, emails, IPs, phones, addresses and known names with [TAG] placeholders."""
    # TODO(lab2.1): Apply the rules, then redact names.
    # Count what you change, per tag.
    # For each (tag, pattern, replacement) in redaction_patterns():
    #     text, n = pattern.subn(replacement, text)   # subn = sub + how many it replaced
    # Then names: longest first, re.escape() each, join with "|", wrap in \b...\b,
    # ignore case, replace with "[NAME]". Skip this step when there are no names.
    # Return RedactionResult(text=..., counts={"EMAIL": 2, ...}) with only the tags you found.
    raise NotImplementedError("TODO(lab2.1): Apply the rules, then redact names.")


def add_counts(total: dict[str, int], more: dict[str, int]) -> None:
    """Add one result's counts into a running total (used for the `make index` report)."""
    for tag, count in more.items():
        total[tag] = total.get(tag, 0) + count
