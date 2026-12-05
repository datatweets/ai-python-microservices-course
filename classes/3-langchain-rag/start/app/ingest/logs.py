"""Turn device logs (data/logs/*.log) into one document per device per ISO week. Given code.

One line per event is too small to search well, and a whole month is too big. A week of
one device's events is a useful unit: "what did NW-7Q2K9P4M do in week 45?"
Every line is redacted (operator emails and IP addresses appear in login lines).
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from app.ingest.documents import SourceDocument
from app.ingest.redact import add_counts, redact

LINE_RE = re.compile(
    r"^(?P<ts>\S+) (?P<host>\S+) (?P<proc>[\w-]+)\[\d+\]: (?P<severity>[A-Z]+) (?P<rest>.*)$"
)
DEVICE_RE = re.compile(r" ?serial=(?P<serial>\S+) model=(?P<model>\S+) fw=(?P<fw>\S+)")
ALARM_RE = re.compile(r"\b([A-Z]+(?:_[A-Z]+)+) raised\b")


def iso_week(timestamp: str) -> str:
    """ "2026-11-03T16:24:00Z" -> "2026-W45"."""
    year, week, _ = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).isocalendar()
    return f"{year}-W{week:02d}"


def parse_log_file(path: Path) -> dict[str, list[tuple[str, str, str]]]:
    """Group one file's lines by ISO week: week -> [(timestamp, severity, message)]."""
    weeks: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        match = LINE_RE.match(line)
        if match:
            # The device fields repeat on every line; the document heading carries them once.
            message = DEVICE_RE.sub("", match["rest"])
            weeks[iso_week(match["ts"])].append((match["ts"], match["severity"], message))
    return weeks


def device_info(path: Path) -> tuple[str, str, str]:
    """(serial, model, firmware) from the first line that has them."""
    for line in path.read_text(encoding="utf-8").splitlines():
        found = DEVICE_RE.search(line)
        if found:
            return found["serial"], found["model"], found["fw"]
    raise ValueError(f"{path.name}: no serial/model/fw fields found")


def load_log_documents(
    logs_dir: Path,
    *,
    known_names: Iterable[str] = (),
    redaction_counts: dict[str, int] | None = None,
) -> list[SourceDocument]:
    """One redacted SourceDocument per device per week, sorted by serial and week."""
    names = list(known_names)
    docs = []
    for path in sorted(logs_dir.glob("*.log")):
        serial, model, firmware = device_info(path)
        for week, entries in sorted(parse_log_file(path).items()):
            body = "\n".join(f"{ts} {severity} {message}" for ts, severity, message in entries)
            cleaned = redact(body, names)
            if redaction_counts is not None:
                add_counts(redaction_counts, cleaned.counts)
            alarms = sorted({a for _, _, message in entries for a in ALARM_RE.findall(message)})
            title = f"Device log {serial} ({model}) week {week}"
            docs.append(
                SourceDocument(
                    doc_id=f"log-{serial.lower()}-{week.lower()}",
                    source="log",
                    model=model,
                    version=None,
                    title=title,
                    text=f"# {title}\nFirmware {firmware}. Alarms raised: "
                    f"{', '.join(alarms) or 'none'}.\n\n{cleaned.text}",
                    metadata={"serial": serial, "week": week, "alarms": ",".join(alarms)},
                )
            )
    return docs
