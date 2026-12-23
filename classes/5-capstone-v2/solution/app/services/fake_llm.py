"""FakeDiagnosisLLM: a real LangChain chat model that never calls the network. Given code.

It answers like a careful, very literal assistant. For a diagnosis it copies sentences
from the best sources in the prompt and cites their chunk ids; when no source scores
above its threshold it says "insufficient evidence". It is deterministic: the same
prompt always gives the same answer, which is what you want in a unit test.

Because it subclasses `BaseChatModel`, everything LangChain does with a chat model works
with it: `prompt | llm`, `.invoke()`, `.batch()`, callbacks and `with_structured_output()`.
Like a hand-written fake behind an interface in C#, but the "interface" is LangChain's.
"""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable

from app.rag.prompts import SourceBlock, parse_sources
from app.services.embeddings import tokenize
from app.services.llm import estimate_tokens, json_schema_structured_output, render_messages

SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9*])")
LIST_MARK_RE = re.compile(r"^\s*(?:\d+\.|[-*])\s+")
INSUFFICIENT_SUMMARY = "The sources do not cover this question, so I can't answer it safely."

# Lab 3.1 triage: keyword -> (alarm code, component). First match wins.
TRIAGE_RULES: tuple[tuple[str, str, str], ...] = (
    ("fan", "FAN_FAIL", "front fan modules"),
    ("vswr", "VSWR_HIGH", "Tx coax and N-type connector"),
    ("reflected", "VSWR_HIGH", "Tx coax and N-type connector"),
    ("reference", "REF_LOSS", "REF jack and site reference"),
    ("ref_loss", "REF_LOSS", "REF jack and site reference"),
    ("rx_no_signal", "RX_NO_SIGNAL", "Rx coax on the Rx BNC jack"),
    ("rx led", "RX_NO_SIGNAL", "Rx coax on the Rx BNC jack"),
    ("receive", "RX_NO_SIGNAL", "Rx coax on the Rx BNC jack"),
    ("hot", "PA_TEMP_HIGH", "fan grill and cabinet spacing"),
    ("temp", "PA_TEMP_HIGH", "fan grill and cabinet spacing"),
    ("overheat", "PA_TEMP_HIGH", "fan grill and cabinet spacing"),
    ("ac_fail", "AC_FAIL", "AC supply and battery revert"),
    ("mains", "AC_FAIL", "AC supply and battery revert"),
    ("battery", "AC_FAIL", "AC supply and battery revert"),
    ("power", "TX_POWER_LOW", "PA FRU and channel power setting"),
    ("coverage", "TX_POWER_LOW", "PA FRU and channel power setting"),
)


def sentences(text: str) -> list[str]:
    """Split a chunk into short candidate steps: list items and sentences, cleaned up."""
    pieces: list[str] = []
    for block in re.split(r"\n\s*\n|\n(?=\s*(?:\d+\.|[-*|])\s)", text):
        line = " ".join(block.split())
        if not line or line.startswith("|") or line.startswith("<!--"):
            continue  # tables and HTML comments are not steps
        line = LIST_MARK_RE.sub("", line).replace("**", "")
        pieces.extend(part.strip() for part in SENTENCE_END_RE.split(line) if part.strip())
    return [piece for piece in pieces if len(piece) >= 12]


def line_after(label: str, text: str) -> str:
    """The rest of the first line that starts with `label` ("Question:" -> the question)."""
    for line in text.splitlines():
        if line.startswith(label):
            return line[len(label) :].strip()
    return ""


class FakeDiagnosisLLM(BaseChatModel):
    """A deterministic, extractive stand-in for Gemini. `calls` counts how often it ran."""

    model_name: str = "fake-diagnosis-llm"
    abstain_score_threshold: float = 0.2
    max_steps: int = 4
    max_sources: int = 2
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        """LangChain's name for this kind of model (shows up in traces)."""
        return "fake-diagnosis"

    def with_structured_output(  # type: ignore[override]
        self, schema: Any, *, include_raw: bool = False, **kwargs: Any
    ) -> Runnable[LanguageModelInput, Any]:
        """Same mechanics as Gemini: bind a JSON schema, then parse the JSON reply."""
        return json_schema_structured_output(self, schema, include_raw=include_raw)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Answer from the prompt alone: diagnosis, triage hint or a one-sentence summary."""
        self.calls += 1
        prompt = render_messages(messages)
        schema = kwargs.get("response_json_schema") or {}
        title = schema.get("title")
        if title == "DiagnosisAnswer":
            text = json.dumps(self.diagnose(prompt))
        elif title == "TriageHint":
            text = json.dumps(self.triage(prompt))
        elif title:
            text = json.dumps(self.fill_schema(schema))
        else:
            text = self.summarize(prompt)
        message = AIMessage(
            content=text,
            usage_metadata={
                "input_tokens": estimate_tokens(prompt),
                "output_tokens": estimate_tokens(text),
                "total_tokens": estimate_tokens(prompt) + estimate_tokens(text),
            },
            response_metadata={"provider": "fake", "model_name": self.model_name},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    # ---- The three behaviors ----

    def diagnose(self, prompt: str) -> dict[str, Any]:
        """Steps copied from the strongest sources, each citing its chunk id."""
        strong = [s for s in parse_sources(prompt) if s.score >= self.abstain_score_threshold]
        if not strong:
            return {"summary": INSUFFICIENT_SUMMARY, "steps": [], "insufficientEvidence": True}
        picked = strong[: self.max_sources]
        question_words = set(tokenize(line_after("Question:", prompt)))
        candidates = []
        for rank, source in enumerate(picked):
            for position, sentence in enumerate(sentences(source.text)):
                overlap = len(question_words & set(tokenize(sentence)))
                candidates.append((-overlap, rank, position, sentence, source.chunk_id))
        best = sorted(candidates)[: self.max_steps]
        best.sort(key=lambda c: (c[1], c[2]))  # back to reading order
        steps = [
            {"order": n, "action": sentence[:400], "citations": [chunk_id]}
            for n, (_, _, _, sentence, chunk_id) in enumerate(best, start=1)
        ]
        return {
            "summary": self.summary_for(picked[0]),
            "steps": steps,
            "insufficientEvidence": not steps,
        }

    @staticmethod
    def summary_for(source: SourceBlock) -> str:
        """'From <section> (<doc>): <first sentence>'."""
        first = next(iter(sentences(source.text)), "")
        return f"From {source.section} ({source.doc_id}): {first}"[:600]

    @staticmethod
    def triage(prompt: str) -> dict[str, Any]:
        """Match symptom keywords against TRIAGE_RULES."""
        symptoms = line_after("Symptoms:", prompt).lower()
        for keyword, alarm, component in TRIAGE_RULES:
            if keyword in symptoms:
                reason = f"The symptoms mention '{keyword}'."
                return {"likelyAlarm": alarm, "component": component, "reason": reason}
        return {"likelyAlarm": "UNKNOWN", "component": "unknown", "reason": "No known keyword."}

    @staticmethod
    def summarize(prompt: str) -> str:
        """The first sentence of the text after the last ':' line of the human message."""
        body = prompt.rsplit("[human]\n", 1)[-1]
        body = body.split("\n\n", 1)[-1] if "\n\n" in body else body
        first = next(iter(sentences(body)), body.strip())
        words = first.split()
        return " ".join(words[:30])

    @staticmethod
    def fill_schema(schema: dict[str, Any]) -> dict[str, Any]:
        """Any other schema: empty strings, zeros and false, so parsing still works."""
        defaults = {"string": "", "integer": 0, "number": 0.0, "boolean": False, "array": []}
        properties = schema.get("properties", {})
        return {name: defaults.get(prop.get("type", "string")) for name, prop in properties.items()}
