"""Lab 3.0: a model, a prompt, and a tiny RAG (basics/llm.py, basics/rag.py).

The answers are recordings of the real model (data/recordings/basics/): no key, no cost.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from basics import rag
from basics.llm import Triage, cost_usd, triage
from basics.model import NoRecordingError, Reply, ask
from basics.notes import load_notes
from basics.rag import NOT_IN_NOTES, answer, build_prompt

pytestmark = pytest.mark.lab3_0

SENSITIVITY = "What is the receiver sensitivity of the SLR 5500?"
WIRE = "What size wire do I need to bond the repeater to the site ground?"
PRICE = "How much does a replacement power supply module cost?"


def need_fields() -> None:
    missing = [name for name in ("alarm", "part") if name not in Triage.model_fields]
    if missing:
        pytest.fail(f"TODO(lab3.0): Step 3.0.4: give Triage its two fields\nMissing: {missing}")


# ---- Step 3.0.3: cost ----


def test_cost_uses_both_prices() -> None:
    assert cost_usd(Reply("", 1_000_000, 0)) == pytest.approx(0.10), "A million tokens in: $0.10"
    assert cost_usd(Reply("", 0, 1_000_000)) == pytest.approx(0.40), "A million tokens out: $0.40"
    assert cost_usd(Reply("", 917, 51)) == pytest.approx(0.0001121)


# ---- Step 3.0.4: a fixed shape ----


def test_triage_model_allows_only_known_alarms() -> None:
    need_fields()
    assert Triage.model_validate({"alarm": "FAN_FAIL", "part": "fan"}).model_dump() == {
        "alarm": "FAN_FAIL",
        "part": "fan",
    }
    with pytest.raises(ValidationError):
        Triage.model_validate({"alarm": "SOMETHING_ELSE", "part": "fan"})


@pytest.mark.parametrize(
    ("message", "alarm"),
    [
        ("Fan alarm since the last site visit, one fan is not turning.", "FAN_FAIL"),
        ("The Reference light went off after the thunderstorm.", "REF_LOSS"),
        ("The cabinet door squeaks.", "UNKNOWN"),
    ],
)
def test_triage_returns_a_checked_object(message: str, alarm: str) -> None:
    need_fields()
    result = triage(message)
    assert isinstance(result, Triage), "Return a Triage object, not the JSON text"
    assert result.model_dump()["alarm"] == alarm


# ---- Step 3.0.5: the prompt ----


def test_build_prompt_numbers_the_notes() -> None:
    first, second = load_notes()[:2]
    prompt = build_prompt("Which kit?", [first, second])
    assert prompt.startswith("Notes:"), "Start with the line 'Notes:'"
    assert f"[1] {first.title}\n{first.text}" in prompt, "[1], the title, then the text below it"
    assert f"[2] {second.title}\n{second.text}" in prompt, "The second note is number 2"
    assert prompt.endswith("Question: Which kit?"), "The question comes last"


# ---- Step 3.0.6: the tiny RAG ----


def test_answer_cites_the_note_it_used() -> None:
    result = answer(SENSITIVITY)
    assert "0.22" in result.text
    assert [note.title for note in result.sources] == ["3. Receiver specifications"], (
        "Keep only the notes whose number is in the answer, not all three"
    )
    assert not result.declined


def test_answer_can_cite_two_notes() -> None:
    result = answer(WIRE)
    assert "8 AWG" in result.text
    assert len(result.sources) == 2, "The answer says [1, 2]: keep both notes"


def test_answer_declines_when_the_notes_do_not_say() -> None:
    result = answer(PRICE)
    assert result.text == NOT_IN_NOTES
    assert result.declined, "Set declined=True when the reply is NOT IN THE NOTES"
    assert result.sources == []


def test_answer_puts_the_notes_in_the_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, str]] = []

    def fake_ask(system: str, prompt: str) -> Reply:
        seen.append((system, prompt))
        return Reply("It is 0.22 uV [2].", 1, 1)

    monkeypatch.setattr(rag, "ask", fake_ask)
    result = answer(SENSITIVITY, k=2)
    assert seen[0][0] == rag.RULES, "Send RULES as the system prompt"
    assert "[2]" in seen[0][1] and "[3]" not in seen[0][1], "k=2 means two notes in the prompt"
    assert len(result.sources) == 1


# ---- Given code ----


def test_an_unknown_prompt_says_what_to_do() -> None:
    with pytest.raises(NoRecordingError, match="word for word"):
        ask("", "This was never asked.")
