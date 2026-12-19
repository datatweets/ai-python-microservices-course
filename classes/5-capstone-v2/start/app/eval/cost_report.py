"""What did the live calls cost? `make cost` (or `make e2e-cost` for the Docker stack).

Every live call writes one JSON log line (app/services/usage.py):

    {"msg": "live-call", "what": "chat", "inputTokens": 1925, "outputTokens": 284,
     "costUsd": 0.0013, ...}

This reads a log, keeps those lines, and adds them up by kind of call:

    what              calls   tokens in   tokens out      cost
    text-to-speech        1          43          356   $0.0043
    chat                  2        3851          578   $0.0026
    ...
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class CostRow:
    """One kind of call (chat, vision, speech-to-text, ...) and what it cost in total."""

    what: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def live_calls(lines: Iterable[str]) -> list[dict[str, Any]]:
    """Given: the `live-call` records in a log. Other lines (uvicorn, warnings) are skipped."""
    calls = []
    for line in lines:
        start = line.find("{")
        if start < 0:
            continue
        try:
            record = json.loads(line[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and record.get("msg") == "live-call":
            calls.append(record)
    return calls


def cost_report(calls: list[dict[str, Any]]) -> list[CostRow]:
    """One CostRow per kind of call ("what"), the most expensive first."""
    # TODO(lab5.3): Add up the calls by "what", then sort by cost.
    # Keep a dict from "what" to its CostRow. For each call: find (or make) its row, then
    # add 1 call, its "inputTokens", its "outputTokens" and its "costUsd".
    # Return the rows, the most expensive first.
    raise NotImplementedError("TODO(lab5.3): Add up the calls by 'what', then sort by cost.")


def print_report(rows: list[CostRow]) -> None:
    """Given: the table, and the total."""
    if not rows:
        print("No live calls in this log. Was the API running with LLM=gemini?")
        return
    print(f"{'what':16s}{'calls':>7s}{'tokens in':>12s}{'tokens out':>12s}{'cost':>10s}")
    for row in rows:
        print(
            f"{row.what:16s}{row.calls:7d}{row.input_tokens:12d}{row.output_tokens:12d}"
            f"{'$' + format(row.cost_usd, '.4f'):>10s}"
        )
    total = sum(row.cost_usd for row in rows)
    calls = sum(row.calls for row in rows)
    print(f"{'total':16s}{calls:7d}{'':24s}{'$' + format(total, '.4f'):>10s}")


def main(argv: list[str] | None = None) -> int:
    """`python -m app.eval.cost_report api.log` (or `-` to read the log from stdin)."""
    args = argv if argv is not None else sys.argv[1:]
    source = args[0] if args else "api.log"
    if source == "-":
        lines: Iterable[str] = sys.stdin
    else:
        path = Path(source)
        if not path.is_file():
            print(f"✘ {source} not found. `make run LLM=gemini` writes api.log.")
            return 1
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print_report(cost_report(live_calls(lines)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
