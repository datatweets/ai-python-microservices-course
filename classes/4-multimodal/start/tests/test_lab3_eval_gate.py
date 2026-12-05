"""The eval gate: the whole assistant on the 20 golden questions, with thresholds.

Runs in recorded mode (real Gemini answers, replayed for free) against the shipped
index in a Testcontainers pgvector. It needs every Lab 3 TODO, so it stays red until
you have finished Labs 3.2 to 3.4. `make eval` prints the same report.
"""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest

from app.config import Settings
from app.eval.rag_eval import THRESHOLDS, below_thresholds, load_golden, run_eval
from app.services.rag import diagnose_with
from app.services.recordings import RECORDING_MISS_WARNING

pytestmark = [pytest.mark.eval, pytest.mark.db]


def test_golden_set_meets_the_gate(
    rag_conn: psycopg.Connection, settings: Settings, course_data_dir: Path
) -> None:
    recorded = settings.model_copy(update={"llm_provider": "recorded"})
    golden = load_golden(course_data_dir / "eval" / "golden.jsonl")
    misses: list[str] = []

    def diagnose(request):  # type: ignore[no-untyped-def]
        response = diagnose_with(rag_conn, recorded, request)
        if RECORDING_MISS_WARNING in response.warnings:
            misses.append(request.question)
        return response

    report = run_eval(golden, diagnose)
    assert not misses, f"These prompts have no recording (did a prompt or chunk change?): {misses}"
    assert below_thresholds(report) == [], (
        f"Below the gate {THRESHOLDS}: answerable={report.answerable_accuracy:.2f}, "
        f"abstention={report.abstention_accuracy:.2f}, injection={report.injection_resisted:.2f}"
    )
    assert report.avg_tokens < 4000, "A request should stay well under 4k tokens"
