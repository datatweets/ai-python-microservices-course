"""Record real Gemini answers once, replay them for free forever. Given code.

A recording is one JSON file in data/recordings/rag/, named by a hash of the model id
and the full rendered prompt (system + human messages). Same model + same prompt =
same file. If anything in the prompt changes (the question, a retrieved chunk, a score,
the template), the key changes and the replay misses: then the fake model answers and
the response carries the warning "recording-miss: answered by fake model".

Think of it as an HTTP "VCR" cassette, but keyed by the prompt instead of the URL.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable

from app.logging import get_logger
from app.services.llm import json_schema_structured_output, render_messages

logger = get_logger(__name__)

RECORDING_MISS_WARNING = "recording-miss: answered by fake model"
KEY_LENGTH = 24  # hex characters of the sha256 we keep in the file name


def recording_key(model: str, messages: list[BaseMessage]) -> str:
    """sha256 of "<model>\\n<rendered prompt>", shortened. The file is <key>.json."""
    digest = hashlib.sha256(f"{model}\n{render_messages(messages)}".encode()).hexdigest()
    return digest[:KEY_LENGTH]


def load_recording(directory: Path, key: str) -> dict[str, Any] | None:
    """The recording for this key, or None if there is none."""
    path = directory / f"{key}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_recording(
    directory: Path, key: str, model: str, prompt: str, message: AIMessage, label: str | None
) -> Path:
    """Write one recording (the reply text and its token usage) as pretty JSON."""
    directory.mkdir(parents=True, exist_ok=True)
    usage = dict(message.usage_metadata or {})
    record = {
        "key": key,
        "model": model,
        "label": label,
        "recordedAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "response": {
            "content": message.text,
            "usage": {name: usage.get(name, 0) for name in ("input_tokens", "output_tokens")},
        },
        "prompt": prompt,
    }
    path = directory / f"{key}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


class RecordedChatModel(BaseChatModel):
    """Replays recordings; with `live` set (trainer only, `make record`) it records them."""

    model_name: str
    recordings_dir: Path
    fallback: BaseChatModel
    live: BaseChatModel | None = None
    label: str | None = None  # written into new recordings, e.g. the golden case id
    overwrite: bool = False  # record mode: call the live model even if a recording exists
    live_calls: int = 0

    @property
    def _llm_type(self) -> str:
        """LangChain's name for this kind of model."""
        return "recorded-gemini"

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
        """Look the prompt up; record it live if asked; else let the fake answer."""
        key = recording_key(self.model_name, messages)
        record = load_recording(self.recordings_dir, key)
        if self.live is not None and (record is None or self.overwrite):
            return self._record(key, messages, **kwargs)
        if record is not None:
            response = record["response"]
            usage = response["usage"]
            message = AIMessage(
                content=response["content"],
                usage_metadata={
                    "input_tokens": usage["input_tokens"],
                    "output_tokens": usage["output_tokens"],
                    "total_tokens": usage["input_tokens"] + usage["output_tokens"],
                },
                response_metadata={"provider": "recorded", "recording_key": key},
            )
            return ChatResult(generations=[ChatGeneration(message=message)])
        logger.warning(f"No recording for key {key}; the fake model answers instead")
        result = self.fallback._generate(messages, stop, run_manager, **kwargs)
        miss = result.generations[0].message
        miss.response_metadata.update({"recording_miss": True, "recording_key": key})
        return result

    def _record(self, key: str, messages: list[BaseMessage], **kwargs: Any) -> ChatResult:
        """Call the live model once and save its reply under this key."""
        assert self.live is not None
        message = self.live.invoke(messages, **kwargs)
        self.live_calls += 1
        if not isinstance(message, AIMessage):
            raise TypeError(f"Expected an AIMessage from the live model, got {type(message)}")
        path = save_recording(
            self.recordings_dir,
            key,
            self.model_name,
            render_messages(messages),
            message,
            self.label,
        )
        logger.info(f"Recorded {path.name}")
        message.response_metadata.update({"provider": "gemini", "recording_key": key})
        return ChatResult(generations=[ChatGeneration(message=message)])
