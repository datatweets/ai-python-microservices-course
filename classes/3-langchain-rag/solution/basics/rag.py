"""Lab 3.0: a tiny RAG. Find the right notes, put them in the prompt, answer only from them.

Run it:   uv run python -m basics.rag "What is the receiver sensitivity of the SLR 5500?"
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field

from basics.model import ask  # noqa: F401 (used in a TODO)
from basics.notes import Note, nearest  # noqa: F401 (used in a TODO)

NOT_IN_NOTES = "NOT IN THE NOTES"

RULES = (
    "Answer using only the notes. Put the number of the note after each fact, like [1]. "
    f"If the notes do not answer the question, reply exactly: {NOT_IN_NOTES}"
)


@dataclass(frozen=True)
class Answer:
    """The model's text, the notes it cited, and whether it declined."""

    text: str
    sources: list[Note] = field(default_factory=list)
    declined: bool = False


def cited_numbers(text: str) -> set[int]:
    """The note numbers in an answer: "8 AWG [1, 2]." gives {1, 2}. Given code."""
    return {
        int(n) for group in re.findall(r"\[([\d, ]+)\]", text) for n in re.findall(r"\d+", group)
    }


def build_prompt(question: str, notes: Sequence[Note]) -> str:
    """The notes, numbered from 1, and then the question."""
    blocks = [f"[{n}] {note.title}\n{note.text}" for n, note in enumerate(notes, start=1)]
    return "Notes:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"


def answer(question: str, k: int = 3) -> Answer:
    """Retrieve, build the prompt, ask. Then say which notes the answer cites."""
    notes = nearest(question, k)
    reply = ask(RULES, build_prompt(question, notes))
    if reply.text == NOT_IN_NOTES:
        return Answer(reply.text, declined=True)
    cited = cited_numbers(reply.text)
    return Answer(reply.text, [note for n, note in enumerate(notes, start=1) if n in cited])


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What is the receiver sensitivity of the SLR 5500?"
    result = answer(question)
    print(result.text)
    for note in result.sources:
        print(f"  source: {note.title}")


if __name__ == "__main__":
    main()
