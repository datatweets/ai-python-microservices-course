"""The approved wiring specs: data/wiring/<model>-wiring.md, one table row per port. Given.

Why files and not the vector index? A wiring rule is an exact fact we look up by model and
port, not a passage we search for by meaning. A lookup can't return "the closest rule": it
finds the rule or says there is none. The spec is still cited, like a RAG answer.

    | Port | Must have | Cable |
    | Rx   | cable     | receive coax (RG-58) with a BNC plug, to the receive surge arrestor |
    | REF  | nothing   | no external reference at Northwind sites: leave the REF jack open |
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
    """'ethernet  1' -> 'ETHERNET 1': compare labels the way a technician reads them."""
    return " ".join(label.upper().replace("_", " ").split())


def slug(text: str) -> str:
    """'Ethernet 1' -> 'ethernet-1', for citation ids."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


MUST_HAVE = ("cable", "nothing")


@dataclass(frozen=True)
class WiringRule:
    """One row: this port must have a cable plugged in ("cable"), or stay empty ("nothing")."""

    port: str
    must_have: str  # "cable" or "nothing"
    cable: str  # which cable, or why the port stays empty

    @property
    def expected(self) -> str:
        """What belongs in this port, in words: the cable, or "nothing"."""
        return self.cable if self.must_have == "cable" else "nothing"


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
        """The citation for one rule, e.g. slr5500-wiring-v1.0#rx."""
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
        if len(cells) != 3:
            raise ValueError(f"The {model} wiring spec has a row without 3 cells: {row}")
        port, must_have, cable = cells
        if must_have not in MUST_HAVE:
            raise ValueError(
                f"The {model} wiring spec says '{must_have}' for {port}: use cable or nothing."
            )
        rules.append(WiringRule(port, must_have, cable))
    return WiringSpec(model, header["source"], header["version"], header["section"], tuple(rules))


def load_wiring_specs(data_dir: Path | None) -> dict[str, WiringSpec]:
    """Every spec in data/wiring, by model ('SLR5500'). Empty without data/."""
    folder = data_dir / "wiring" if data_dir else None
    if folder is None or not folder.is_dir():
        return {}
    specs = {}
    for path in sorted(folder.glob("*-wiring.md")):
        model = path.name.removesuffix("-wiring.md").upper()
        specs[model] = parse_spec(model, path.read_text(encoding="utf-8"))
    return specs
