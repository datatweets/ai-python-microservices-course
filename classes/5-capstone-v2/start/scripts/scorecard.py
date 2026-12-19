"""The scorecard for the rack check: recorded vs live, the chat answers, cost and speed.

Usage (Lab 5.4, with the key in .env; `make db-up && make index` for part 2):
    make scorecard                 # the 13 photos + the 20 golden questions: about 4 cents
    make scorecard ARGS=--quick    # the 13 photos + 9 golden questions: about 3 cents

It prints the scorecard and writes scorecard.md, to read with the room and keep:

1. The rack test set: the 13 labelled photos, once on the recordings (free) and once live.
2. The chat answers: the Day 3 golden set, recorded and live (skipped without the database).
3. Cost and speed: dollars per part, and seconds per photo and per answer.

Live answers can change from run to run. Run it twice and compare: a score that moves is
a score you can't quote alone.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import psycopg

from app.config import Settings
from app.db.connection import connect, init_schema, postgres_fix
from app.eval.rack_eval import Outcome, PhotoResult, evaluate, totals
from app.eval.rag_eval import EvalReport, load_golden, run_eval
from app.models.diagnosis import DiagnosisRequest, DiagnosisResponse
from app.paths import find_data_dir
from app.services.rag import diagnose_with
from app.services.usage import spent_so_far

QUICK = ("g01", "g02", "g05", "g09", "g13", "g15", "g16", "g17", "g18")


def spent() -> float:
    """Dollars spent on live calls so far, in this process."""
    return spent_so_far()[0]


def outcome_cells(counts: Counter[Outcome]) -> str:
    return (
        f"{counts['right']} | {counts['safe']} | {counts['false_alarm']} | {counts['missed_fault']}"
    )


def dangerous(results: list[PhotoResult]) -> list[str]:
    """One line per missed fault: the port checks that said "fine" when it wasn't."""
    return [
        f"- {photo.file}: {port.port} (expected {port.expected}, got {port.got})"
        for photo in results
        for port in photo.ports
        if port.outcome == "missed_fault"
    ]


def timed(
    conn: psycopg.Connection, settings: Settings
) -> tuple[Callable[[DiagnosisRequest], DiagnosisResponse], list[float]]:
    """A diagnose function that also keeps the seconds of each answer."""
    seconds: list[float] = []

    def diagnose(request: DiagnosisRequest) -> DiagnosisResponse:
        started = time.perf_counter()
        response = diagnose_with(conn, settings, request)
        seconds.append(time.perf_counter() - started)
        return response

    return diagnose, seconds


def scores(report: EvalReport) -> str:
    """The three golden-set scores, in one cell."""
    return (
        f"{report.answerable_accuracy:.2f} / {report.abstention_accuracy:.2f} / "
        f"{report.injection_resisted:.2f}"
    )


def golden_section(base: Settings, recorded: Settings, live: Settings, quick: bool) -> list[str]:
    """Part 2: the golden set, recorded and live; a note instead if there's no database."""
    golden = load_golden(find_data_dir(base) / "eval" / "golden.jsonl")
    if quick:
        golden = [case for case in golden if case.id in QUICK]
    try:
        conn = connect(base.database_url)
    except psycopg.OperationalError:
        return [f"Skipped: can't reach the knowledge database. {postgres_fix()}"]
    with conn:
        init_schema(conn)
        rec_fn, rec_seconds = timed(conn, recorded)
        live_fn, live_seconds = timed(conn, live)
        rec_report = run_eval(golden, rec_fn)
        live_report = run_eval(golden, live_fn)
    misses = ", ".join(r.case_id for r in live_report.results if not r.passed) or "none"
    return [
        f"{len(golden)} golden questions (answerable / abstention / injection).",
        "",
        "| | Recorded | Live |",
        "| --- | --- | --- |",
        f"| Scores (gate 0.80 / 0.75 / 1.00) | {scores(rec_report)} | {scores(live_report)} |",
        f"| Seconds per answer | {sum(rec_seconds) / len(rec_seconds):.2f} | "
        f"{sum(live_seconds) / len(live_seconds):.2f} |",
        "",
        f"Live misses: {misses}",
    ]


def main(argv: list[str] | None = None) -> int:
    """Build the scorecard; exit 1 if the key is missing."""
    parser = argparse.ArgumentParser(description="The rack check's scorecard.")
    parser.add_argument("--quick", action="store_true", help="9 golden questions, not 20")
    parser.add_argument("--out", type=Path, default=Path("scorecard.md"))
    args = parser.parse_args(argv)

    base = Settings()  # reads .env: the key, and where the database is
    if base.google_api_key is None and not base.google_use_vertex:
        print("✘ No key in .env. The scorecard runs live: add FIELDASSIST_GOOGLE_API_KEY.")
        return 1
    recorded = base.model_copy(
        update={"llm_provider": "recorded", "embedding_provider": "precomputed"}
    )
    live = base.model_copy(update={"llm_provider": "gemini", "embedding_provider": "gemini"})

    print("1/3 The rack test set, recorded and live ...")
    rec_photos = evaluate(recorded)
    started, before = time.perf_counter(), spent()
    live_photos = evaluate(live)
    photo_seconds = (time.perf_counter() - started) / len(live_photos)
    photo_cost = spent() - before

    print("2/3 The chat answers, recorded and live ...")
    before = spent()
    golden = golden_section(base, recorded, live, args.quick)
    golden_cost = spent() - before

    print("3/3 Writing the scorecard ...")
    checks = sum(len(photo.ports) for photo in rec_photos)
    out = [
        "# Scorecard: the rack check",
        "",
        f"## 1. The rack test set ({len(rec_photos)} photos, {checks} port checks)",
        "",
        "| | Right | Safe | False alarm | Missed fault |",
        "| --- | --- | --- | --- | --- |",
        f"| Recorded | {outcome_cells(totals(rec_photos))} |",
        f"| Live | {outcome_cells(totals(live_photos))} |",
        "",
        'Missed faults, live (the port checks that said "fine" when it wasn\'t):',
        "",
        *(dangerous(live_photos) or ["- none"]),
        "",
        "## 2. The chat answers (the Day 3 golden set)",
        "",
        *golden,
        "",
        "## 3. Cost and speed",
        "",
        "| Part | Dollars |",
        "| --- | --- |",
        f"| Rack photos, live ({photo_seconds:.1f} s a photo) | {photo_cost:.4f} |",
        f"| Chat answers, live | {golden_cost:.4f} |",
        f"| **Total** | **{spent():.4f}** |",
        "",
    ]
    text = "\n".join(out)
    args.out.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"\n✔ Written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
