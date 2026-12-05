"""Lab 3.1: your first LangChain chains.

A chain is a pipeline of steps joined with `|` (LCEL, LangChain Expression Language):

    prompt | llm | parser
    (dict -> messages -> AIMessage -> str or a Pydantic object)

Every step is a `Runnable`, so every chain has `.invoke()`, `.batch()` and `.stream()`.
The chains take any chat model: the fake in tests, Gemini (or its recordings) in the app.
"""

from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser  # noqa: F401 (used in a TODO)
from langchain_core.runnables import Runnable

from app.models.diagnosis import TriageHint  # noqa: F401 (used in a TODO)
from app.rag.prompts import SUMMARY_PROMPT, TRIAGE_PROMPT  # noqa: F401 (used in a TODO)


def build_summary_chain(llm: BaseChatModel) -> Runnable[dict[str, Any], str]:
    """A chain that summarizes {"text": ...} in one sentence and returns a plain str."""
    # TODO(lab3.1): Chain the summary prompt, the model and a text parser.
    # Shape: prompt -> model -> parser, joined with |. SUMMARY_PROMPT turns {"text": ...} into
    # chat messages, the model answers with an AIMessage, and a parser that takes the text out
    # of a message makes the chain return a plain str (one is imported above).
    raise NotImplementedError(
        "TODO(lab3.1): Chain the summary prompt, the model and a text parser."
    )


def build_triage_chain(llm: BaseChatModel) -> Runnable[dict[str, Any], Any]:
    """A chain that turns {"model": ..., "symptoms": ...} into a TriageHint object.

    The return type says Any because with_structured_output is typed as "dict or BaseModel";
    at runtime it gives back a TriageHint (the tests check that)."""
    # TODO(lab3.1): Pipe TRIAGE_PROMPT into the structured model.
    # Shape: prompt -> structured model (two steps). llm.with_structured_output(SomeModel)
    # is a Runnable that sends SomeModel's JSON schema to the model and parses the reply into
    # a SomeModel object, so no separate parser step is needed. Here SomeModel is TriageHint.
    raise NotImplementedError("TODO(lab3.1): Pipe TRIAGE_PROMPT into the structured model.")


def triage_inputs(model: str, symptoms: list[str]) -> dict[str, str]:
    """The triage chain's input dict: symptoms joined with "; ". Given code."""
    return {"model": model, "symptoms": "; ".join(symptoms) or "none given"}
