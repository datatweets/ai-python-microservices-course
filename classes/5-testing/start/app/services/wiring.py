"""The approved wiring specs: data/wiring/<model>-wiring.md, one table row per connection. Given.

Why files and not the vector index? A wiring rule is an exact fact we look up by model and
port, not a passage we search for by meaning. A lookup can't return "the closest rule": it
finds the rule or says there is none. The spec is still cited, like a RAG answer.

    | Port | Connects to | At the other end | Cable |
    | TX OUT | TX IN | DUPLEXER DX-2 | coax jumper, tag TX at both ends |
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.models.connections import SpecCitation

HEADER_RE = re.compile(
    r"^Source: (?P<source>\S+) · Version: (?P<version>\S+) · Section: (?P<section>.+)$"
)


def normalize_label(label: str) -> str:
    """'tx  out' -> 'TX OUT': compare labels the way a technician reads them."""
    return " ".join(label.upper().replace("_", " ").split())


def slug(text: str) -> str:
    """'J7 FAN' -> 'j7-fan', for citation ids."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass(frozen=True)
class WiringRule:
    """One row: this port's cable must end at `connects_to`."""

    port: str
    connects_to: str
    other_unit: str
    cable: str


@dataclass(frozen=True)
class WiringSpec:
    """The rules for one equipment model, and where they come from."""

    model: str
    source: str
    version: str
    section: str
    rules: tuple[WiringRule, ...]

    @property
    def ports(self) -> list[str]:
        """The ports this spec has a rule for, in table order."""
        return [rule.port for rule in self.rules]

    def rule_for(self, port: str) -> WiringRule | None:
        """The rule for this port (case and spacing ignored), or None."""
        wanted = normalize_label(port)
        return next((rule for rule in self.rules if normalize_label(rule.port) == wanted), None)

    def citation(self, rule: WiringRule) -> SpecCitation:
        """The citation for one rule, e.g. rx-200-wiring-v3.1#tx-out."""
        return SpecCitation(
            id=f"{self.source}-v{self.version}#{slug(rule.port)}",
            source=self.source,
            version=self.version,
            section=self.section,
        )


def parse_spec(model: str, text: str) -> WiringSpec:
    """Read one spec file: the Source line, then the table rows after the header row."""
    header = next((m for line in text.splitlines() if (m := HEADER_RE.match(line))), None)
    if header is None:
        raise ValueError(f"The {model} wiring spec has no 'Source: ... · Version: ...' line.")
    rows = [line for line in text.splitlines() if line.startswith("|")]
    rules = []
    for row in rows[2:]:  # skip the header row and the | --- | row
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) != 4:
            raise ValueError(f"The {model} wiring spec has a row without 4 cells: {row}")
        rules.append(WiringRule(*cells))
    return WiringSpec(model, header["source"], header["version"], header["section"], tuple(rules))


def load_wiring_specs(data_dir: Path | None) -> dict[str, WiringSpec]:
    """Every spec in data/wiring, by model ('RX-200'). Empty without data/."""
    folder = data_dir / "wiring" if data_dir else None
    if folder is None or not folder.is_dir():
        return {}
    specs = {}
    for path in sorted(folder.glob("*-wiring.md")):
        model = path.name.removesuffix("-wiring.md").upper()
        specs[model] = parse_spec(model, path.read_text(encoding="utf-8"))
    return specs
