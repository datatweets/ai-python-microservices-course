"""Ask a language model. Given code: you only use `ask`.

In class, answers are replayed from recordings of the real model, so nothing costs money
and everyone sees the same thing. The recording is found by the words of your prompt, so
a different prompt has no recording. (Line breaks and extra spaces don't matter.)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from google.genai import types
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.paths import find_data_dir
from app.services.genai_client import build_genai_client
from app.services.usage import record_live_call


class NoRecordingError(LookupError):
    """This exact prompt was never recorded."""


@dataclass(frozen=True)
class Reply:
    """What the model wrote, and how many tokens went in and came out."""

    text: str
    input_tokens: int
    output_tokens: int


def ask(system: str, prompt: str, shape: type[BaseModel] | None = None) -> Reply:
    """Send a system prompt and a user prompt. With `shape`, the reply is JSON of that model."""
    settings = get_settings()
    if settings.llm_provider == "gemini":  # "Try it live": needs the trainer's key
        return ask_live(settings, system, prompt, shape)
    path = recording_path(settings, system, prompt)
    if not path.is_file():
        raise NoRecordingError(
            "There is no recorded answer for this exact prompt. Print your prompt and compare "
            f"it, word for word, with the one in the workbook.\n\nYour prompt was:\n{prompt}"
        )
    saved = json.loads(path.read_text(encoding="utf-8"))
    return Reply(saved["text"], saved["input_tokens"], saved["output_tokens"])


def ask_live(
    settings: Settings, system: str, prompt: str, shape: type[BaseModel] | None = None
) -> Reply:
    """The real call. This is all it takes to use a model from Python."""
    config = types.GenerateContentConfig(
        system_instruction=system or None,
        max_output_tokens=300,
        temperature=0.0,  # the likeliest words: steadier answers, not truer ones
        thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL),
        response_mime_type="application/json" if shape else None,
        response_json_schema=shape.model_json_schema() if shape else None,
    )
    client = build_genai_client(settings)
    response = client.models.generate_content(
        model=settings.llm_model, contents=prompt, config=config
    )
    usage = response.usage_metadata
    input_tokens = (usage.prompt_token_count or 0) if usage else 0
    # Thinking tokens are billed as output too.
    output_tokens = (
        ((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0
    )
    record_live_call("basics", settings.llm_model, input_tokens, output_tokens, settings=settings)
    return Reply((response.text or "").strip(), input_tokens, output_tokens)


def recording_path(settings: Settings, system: str, prompt: str) -> Path:
    """data/recordings/basics/<hash>.json, from the model's name and the words of the prompt."""
    words = " ".join(f"{settings.llm_model} {system} | {prompt}".split())
    key = hashlib.sha256(words.encode("utf-8")).hexdigest()[:24]
    return find_data_dir(settings) / "recordings" / "basics" / f"{key}.json"
