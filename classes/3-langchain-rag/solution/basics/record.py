"""Trainer only: record the model's answers for Lab 3.0, once.

    FIELDASSIST_GOOGLE_API_KEY=... uv run python -m basics.record

It skips prompts that already have a recording. Delete a file to record it again.
"""

from __future__ import annotations

import json

from pydantic import BaseModel

from app.config import get_settings
from basics.llm import TRIAGE_ROLE, Triage
from basics.model import ask_live, recording_path
from basics.notes import nearest
from basics.rag import RULES, build_prompt

CABINET = "How many repeaters can I put in one cabinet, and how should they be spaced?"
WHO = "Which technician fixed the fan alarm at SITE-0029?"
VSWR = "What does VSWR high mean?"
ROOF = "You help a technician on a roof. Answer in one short sentence."
TEACHER = (
    "You teach beginners. Explain simply, with one everyday comparison, in at most three sentences."
)
MESSAGES = [
    "Fan alarm since the last site visit, one fan is not turning.",
    "The Reference light went off after the thunderstorm.",
    "The cabinet door squeaks.",
]
RAG_QUESTIONS = [
    "What is the receiver sensitivity of the SLR 5500?",
    CABINET,
    "What size wire do I need to bond the repeater to the site ground?",
    "How much does a replacement power supply module cost?",
    "How do I upgrade the firmware on an SLR 8000?",
]


def main() -> None:
    settings = get_settings()
    prompts: list[tuple[str, str, type[BaseModel] | None]] = [
        ("", CABINET, None),
        ("", WHO, None),
        (ROOF, VSWR, None),
        (TEACHER, VSWR, None),
        *[(TRIAGE_ROLE, message, Triage) for message in MESSAGES],
        *[(RULES, build_prompt(q, nearest(q)), None) for q in RAG_QUESTIONS],
    ]
    for system, prompt, shape in prompts:
        path = recording_path(settings, system, prompt)
        if path.exists():
            continue
        reply = ask_live(settings, system, prompt, shape)
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {"model": settings.llm_model, "system": system, "prompt": prompt, **vars(reply)}
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{path.name}  {reply.input_tokens}/{reply.output_tokens}  {reply.text[:90]!r}")


if __name__ == "__main__":
    main()
