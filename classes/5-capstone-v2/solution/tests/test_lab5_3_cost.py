"""Lab 5.3: what did the live calls cost? Tests for `cost_report` (no network, no key).

Run only this lab: make lab N=3
"""

from __future__ import annotations

import pytest

from app.eval.cost_report import CostRow, cost_report, live_calls

pytestmark = pytest.mark.lab5_3


def call(what: str, tokens_in: int, tokens_out: int, cost: float) -> dict[str, object]:
    """One `live-call` record, as the API logs it."""
    return {"msg": "live-call", "what": what, "model": "gemini-3.5-flash-lite",
            "inputTokens": tokens_in, "outputTokens": tokens_out, "costUsd": cost}  # fmt: skip


def test_one_call_is_one_row() -> None:
    rows = cost_report([call("chat", 1925, 284, 0.0013)])
    assert rows == [CostRow("chat", 1, 1925, 284, 0.0013)], "One call: one row with its numbers"


def test_calls_of_the_same_kind_are_added_up() -> None:
    rows = cost_report([call("chat", 1925, 284, 0.0013), call("chat", 1900, 300, 0.0013)])
    assert len(rows) == 1, "Two chat calls: still one 'chat' row"
    assert (rows[0].calls, rows[0].input_tokens, rows[0].output_tokens) == (2, 3825, 584)
    assert rows[0].cost_usd == pytest.approx(0.0026)


def test_the_most_expensive_kind_comes_first() -> None:
    rows = cost_report([
        call("speech-to-text", 178, 22, 0.0001),
        call("text-to-speech", 43, 356, 0.0043),
        call("chat", 1926, 294, 0.0013),
    ])  # fmt: skip
    assert [row.what for row in rows] == ["text-to-speech", "chat", "speech-to-text"], (
        "Sort by cost, the most expensive first: sorted(..., key=..., reverse=True)"
    )


def test_no_calls_no_rows() -> None:
    assert cost_report([]) == []


def test_live_calls_reads_only_the_live_call_lines() -> None:
    log = [
        "INFO:     Uvicorn running on http://127.0.0.1:8000",
        '{"ts": "2026-12-19T03:54:09Z", "level": "INFO", "msg": "request handled", "status": 200}',
        '{"ts": "2026-12-19T03:54:10Z", "level": "INFO", "msg": "live-call", "what": "chat", '
        '"inputTokens": 10, "outputTokens": 5, "costUsd": 0.00002}',
        "not json {at all",
    ]
    assert [c["what"] for c in live_calls(log)] == ["chat"]
