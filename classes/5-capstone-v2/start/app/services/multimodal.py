"""Vision, speech-to-text and text-to-speech models in fake, recorded and gemini modes. Given.

Like Day 3's LLM factory, one setting picks the mode for all three (`llm_provider`):

    fake      deterministic, no network: tests use it
    recorded  replays real Gemini answers shipped in data/ (the default: zero cost);
              a miss falls back to the fake and says so in a warning
    gemini    live calls (costs money): timeout, token cap, no silent SDK retries

What each mode replays:
    vision  data/recordings/vision/<sha256[:24]>.json, keyed by the ORIGINAL image's sha256;
            fake mode answers from data/images/labels.json, and "cannot_tell" for unknown images
    STT     data/audio/transcripts.json, keyed by the sha256 of the PCM samples;
            fake mode always hears "[unrecognized audio]"
    TTS     data/recordings/tts/index.json + <key>.wav, keyed by (model, voice, text);
            fake mode makes a short sine tone, so the pipeline is still testable

Cost rules (ARCHITECTURE §9): every live call has a client timeout and a max_output_tokens
cap, and the SDK's retries are off. We retry once ourselves, visibly, on 429 and 5xx.
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Protocol

from fastapi import Depends
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.errors import AppError, MultimodalUnavailableError
from app.logging import get_logger
from app.models.diagnosis import Provider
from app.paths import DataDirNotFoundError, find_data_dir
from app.services.audio import tone_wav, wav_file, wav_pcm
from app.services.recordings import RECORDING_MISS_WARNING
from app.services.usage import PriceKind, record_live_call

logger = get_logger(__name__)

UNRECOGNIZED = "[unrecognized audio]"
TTS_MISS_WARNING = "tts-recording-miss: spoken by the fake tone"
KEY_LENGTH = 24
RETRY_WAIT_SECONDS = 2.0
RETRY_CODES = {429, 500, 502, 503, 504}
# Gemini 3 "thinks" before answering, and thinking tokens count against the output cap.
THINKING = types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL)
# The image's token cost: MEDIUM is about 540 tokens per photo, at any pixel size (LOW about
# 270, HIGH about 1,100; measured on gemini-3.5-flash-lite). MEDIUM keeps our labels readable.
MEDIA_RESOLUTION = types.MediaResolution.MEDIA_RESOLUTION_MEDIUM

STT_PROMPT = (
    "Transcribe this voice message from a field technician exactly, in English. "
    "Return only the words that were spoken, with normal punctuation. "
    "Write the repeater name as SLR 5500, and jack names as printed: Tx, Rx, REF. "
    "If there is no speech, return an empty answer."
)


@dataclass
class ModelReply:
    """A vision or speech-to-text answer: the text, who gave it, and the tokens it cost."""

    text: str
    provider: Provider
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class SpeechAudio:
    """A spoken answer as a WAV file, and who made it."""

    wav: bytes
    provider: Provider
    warnings: list[str] = field(default_factory=list)


class VisionModel(Protocol):
    """Anything that can look at images and answer in a JSON schema."""

    model: str

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> ModelReply:
        """`contents` = inline image parts and the prompt; the reply text is JSON."""
        ...


class SpeechToText(Protocol):
    """Anything that turns a WAV file into text."""

    model: str

    def transcribe(self, wav: bytes) -> ModelReply:
        """The words in the clip (may be empty)."""
        ...


class TextToSpeech(Protocol):
    """Anything that turns text into a WAV file."""

    model: str
    voice: str

    def synthesize(self, text: str) -> SpeechAudio:
        """The text, spoken."""
        ...


# ---- Shared helpers ----


def short_key(text: str) -> str:
    """The first 24 hex characters of a sha256: enough to name a recording file."""
    return hashlib.sha256(text.encode()).hexdigest()[:KEY_LENGTH]


def speech_key(model: str, voice: str, text: str) -> str:
    """How spoken answers are cached and recorded: model, voice and the exact text."""
    return short_key(f"{model}\n{voice}\n{text}")


def data_dir_or_none(settings: Settings) -> Path | None:
    """The course data/ folder, or None if it can't be found (fakes then know nothing)."""
    try:
        return find_data_dir(settings)
    except DataDirNotFoundError:
        return None


def read_json(path: Path) -> Any:
    """A JSON file, or None if it does not exist."""
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def to_sdk_part(content: Any) -> Any:
    """Our inline-part dict ({"inline_data": {...}}) as a google-genai Part; text stays text.

    The SDK wants raw bytes and does the Base64 itself, so a Base64 string is decoded
    first. Over plain REST (JSON) you would send the Base64 string as it is.
    """
    if isinstance(content, dict) and "inline_data" in content:
        blob = content["inline_data"]
        data = blob["data"]
        raw = base64.b64decode(data) if isinstance(data, str) else bytes(data)
        return types.Part(inline_data=types.Blob(mime_type=blob["mime_type"], data=raw))
    return content


def usage_numbers(response: Any) -> tuple[int, int]:
    """(input, output) tokens from a Gemini response; thinking counts as output."""
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return 0, 0
    output = (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)
    return meta.prompt_token_count or 0, output


def call_gemini[T](what: str, call: Callable[[], T], *, model: str, kind: PriceKind = "llm") -> T:
    """Run one live call; on a 429 or 5xx wait a moment and retry once (visibly).

    The call's tokens are priced and logged after (app/services/usage.py).
    """
    for attempt in (1, 2):
        try:
            response = call()
            record_live_call(what, model, *usage_numbers(response), kind=kind)
            return response
        except genai_errors.APIError as exc:
            if exc.code in RETRY_CODES and attempt == 1:
                logger.warning(f"Gemini {what} failed ({exc.code}); retrying once")
                time.sleep(RETRY_WAIT_SECONDS)
                continue
            raise MultimodalUnavailableError(f"Gemini {what} failed ({exc.code}).") from exc
        except AppError:
            raise
        except Exception as exc:  # timeouts, TLS and connection errors
            raise MultimodalUnavailableError(
                f"Gemini {what} failed ({type(exc).__name__})."
            ) from exc
    raise MultimodalUnavailableError(f"Gemini {what} failed twice.")


def gemini_client(settings: Settings, *, api_version: str | None = None) -> Any:
    """A google-genai client with our timeout; a clear error when there is no key."""
    from app.errors import EmbeddingServiceUnavailableError
    from app.services.genai_client import build_genai_client

    try:
        return build_genai_client(
            settings,
            timeout_ms=int(settings.multimodal_timeout_seconds * 1000),
            api_version=api_version,
        )
    except EmbeddingServiceUnavailableError as exc:
        raise MultimodalUnavailableError(
            "No Gemini key: set FIELDASSIST_GOOGLE_API_KEY, or use "
            "FIELDASSIST_LLM_PROVIDER=recorded (no key needed)."
        ) from exc


# ---- Vision ----


class FakeVisionModel:
    """Answers from data/images/labels.json; any other image gets "cannot_tell"."""

    def __init__(self, labels: dict[str, dict[str, Any]], model: str = "fake-vision") -> None:
        self.labels = labels  # sha256 -> {"verdict": ..., "findings": [...]}
        self.model = model
        self.calls = 0

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> ModelReply:
        """The label's verdict at confidence 0.95, or cannot_tell at 0.0 for unknown images."""
        self.calls += 1
        expected = self.labels.get(image_sha256)
        if expected is None:
            answer = {"verdict": "cannot_tell", "findings": [], "confidence": 0.0}
        else:
            sure = 0.2 if expected["verdict"] == "cannot_tell" else 0.95
            answer = {**expected, "confidence": sure}
        text = json.dumps(answer)
        return ModelReply(text, "fake", self.model, 258, max(1, len(text) // 4))


def load_labels(data_dir: Path | None) -> dict[str, dict[str, Any]]:
    """sha256 -> expected answer, from data/images/labels.json (empty without data/)."""
    doc = read_json(data_dir / "images" / "labels.json") if data_dir else None
    return {row["sha256"]: row["expected"] for row in (doc or {}).get("images", [])}


class RecordedVisionModel:
    """Replays data/recordings/vision/<sha256[:24]>.json; a miss asks the fake."""

    def __init__(self, model: str, directory: Path, fallback: FakeVisionModel) -> None:
        self.model, self.directory, self.fallback = model, directory, fallback

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> ModelReply:
        """The recorded reply for this image, or the fake's with a recording-miss warning."""
        record = read_json(self.directory / f"{image_sha256[:KEY_LENGTH]}.json")
        if record is None or record.get("model") != self.model:
            reply = self.fallback.generate(contents, schema=schema, image_sha256=image_sha256)
            reply.warnings.append(RECORDING_MISS_WARNING)
            return reply
        usage = record["response"]["usage"]
        return ModelReply(
            record["response"]["content"],
            "recorded",
            self.model,
            usage["input_tokens"],
            usage["output_tokens"],
        )


class GeminiVisionModel:
    """Live Gemini: images + prompt in, JSON in the given schema out."""

    def __init__(
        self,
        client: Any,
        model: str,
        max_output_tokens: int,
        media_resolution: types.MediaResolution = MEDIA_RESOLUTION,
    ) -> None:
        self.client, self.model, self.max_output_tokens = client, model, max_output_tokens
        self.media_resolution = media_resolution

    def generate(
        self, contents: Sequence[Any], *, schema: type[BaseModel], image_sha256: str
    ) -> ModelReply:
        """One generate_content call with structured output and a token cap."""
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            max_output_tokens=self.max_output_tokens,
            temperature=0.0,
            thinking_config=THINKING,
            media_resolution=self.media_resolution,
        )
        parts = [to_sdk_part(content) for content in contents]
        response = call_gemini(
            "vision",
            lambda: self.client.models.generate_content(
                model=self.model, contents=parts, config=config
            ),
            model=self.model,
        )
        input_tokens, output_tokens = usage_numbers(response)
        return ModelReply(response.text or "", "gemini", self.model, input_tokens, output_tokens)


def build_vision_model(settings: Settings) -> VisionModel:
    """The vision model for `llm_provider`: fake, recorded (default) or gemini."""
    data_dir = data_dir_or_none(settings)
    fake = FakeVisionModel(load_labels(data_dir))
    if settings.llm_provider == "fake":
        return fake
    if settings.llm_provider == "gemini":
        client = gemini_client(settings)
        return GeminiVisionModel(client, settings.vision_model, settings.vision_max_output_tokens)
    folder = (data_dir or Path("data")) / "recordings" / "vision"
    return RecordedVisionModel(settings.vision_model, folder, fake)


# ---- Speech-to-text ----


class FakeSpeechToText:
    """Always hears the same thing (by default: nothing it understands)."""

    def __init__(self, transcript: str = UNRECOGNIZED, model: str = "fake-stt") -> None:
        self.transcript, self.model = transcript, model
        self.calls = 0

    def transcribe(self, wav: bytes) -> ModelReply:
        """The fixed transcript."""
        self.calls += 1
        return ModelReply(self.transcript, "fake", self.model)


class RecordedSpeechToText:
    """Replays data/audio/transcripts.json by the sha256 of the clip's PCM samples."""

    def __init__(self, model: str, transcripts: Path | None, fallback: FakeSpeechToText) -> None:
        self.model, self.fallback = model, fallback
        doc = read_json(transcripts) if transcripts else None
        self.by_sha = {
            clip["pcmSha256"]: clip["recorded"]
            for clip in (doc or {}).get("clips", [])
            if "recorded" in clip
        }

    def transcribe(self, wav: bytes) -> ModelReply:
        """The recorded transcript, or the fake's with a recording-miss warning."""
        record = self.by_sha.get(hashlib.sha256(wav_pcm(wav)).hexdigest())
        if record is None or record.get("model") != self.model:
            reply = self.fallback.transcribe(wav)
            reply.warnings.append(RECORDING_MISS_WARNING)
            return reply
        usage = record.get("usage", {})
        return ModelReply(
            record["transcript"],
            "recorded",
            self.model,
            usage.get("input_tokens", 0),
            usage.get("output_tokens", 0),
        )


class GeminiSpeechToText:
    """Live Gemini: a WAV file + an instruction in, plain text out."""

    def __init__(self, client: Any, model: str, max_output_tokens: int) -> None:
        self.client, self.model, self.max_output_tokens = client, model, max_output_tokens

    def transcribe(self, wav: bytes) -> ModelReply:
        """One generate_content call with the audio inline (fine below about 20 MB)."""
        config = types.GenerateContentConfig(
            max_output_tokens=self.max_output_tokens,
            temperature=0.0,
            thinking_config=THINKING,
        )
        contents = [types.Part.from_bytes(data=wav, mime_type="audio/wav"), STT_PROMPT]
        response = call_gemini(
            "speech-to-text",
            lambda: self.client.models.generate_content(
                model=self.model, contents=contents, config=config
            ),
            model=self.model,
        )
        input_tokens, output_tokens = usage_numbers(response)
        return ModelReply(
            (response.text or "").strip(), "gemini", self.model, input_tokens, output_tokens
        )


def build_speech_to_text(settings: Settings) -> SpeechToText:
    """The speech-to-text model for `llm_provider`."""
    fake = FakeSpeechToText()
    if settings.llm_provider == "fake":
        return fake
    if settings.llm_provider == "gemini":
        client = gemini_client(settings)
        return GeminiSpeechToText(client, settings.stt_model, settings.stt_max_output_tokens)
    data_dir = data_dir_or_none(settings)
    transcripts = data_dir / "audio" / "transcripts.json" if data_dir else None
    return RecordedSpeechToText(settings.stt_model, transcripts, fake)


# ---- Text-to-speech ----


class FakeTextToSpeech:
    """A short sine tone instead of a voice: about 0.1 s per word, at most 3 s."""

    def __init__(self, model: str = "fake-tts", voice: str = "tone") -> None:
        self.model, self.voice = model, voice
        self.calls = 0

    def synthesize(self, text: str) -> SpeechAudio:
        """A tone whose length depends on the number of words."""
        self.calls += 1
        seconds = min(3.0, 0.1 * max(1, len(text.split())))
        return SpeechAudio(tone_wav(seconds), "fake")


class RecordedTextToSpeech:
    """Replays data/recordings/tts/<key>.wav; a miss plays the fake tone."""

    def __init__(self, model: str, voice: str, directory: Path, fallback: FakeTextToSpeech):
        self.model, self.voice, self.directory, self.fallback = model, voice, directory, fallback

    def synthesize(self, text: str) -> SpeechAudio:
        """The recorded WAV for exactly this text, or a tone with a warning."""
        path = self.directory / f"{speech_key(self.model, self.voice, text)}.wav"
        if path.is_file():
            return SpeechAudio(path.read_bytes(), "recorded")
        audio = self.fallback.synthesize(text)
        audio.warnings.append(TTS_MISS_WARNING)
        return audio


def audio_to_wav(data: bytes, mime_type: str) -> bytes:
    """Gemini TTS returns WAV, or raw PCM16 described as "audio/L16;...;rate=24000"."""
    if data[:4] == b"RIFF":
        return data
    rate = 24_000
    for part in mime_type.split(";"):
        name, _, value = part.strip().partition("=")
        if name == "rate" and value.isdigit():
            rate = int(value)
    return wav_file(data, sample_rate=rate)


class GeminiTextToSpeech:
    """Live Gemini TTS (gemini-3.8-flash-lite-tts on api_version v1beta)."""

    def __init__(self, client: Any, model: str, voice: str) -> None:
        self.client, self.model, self.voice = client, model, voice

    def synthesize(self, text: str) -> SpeechAudio:
        """One call; the reply's first part holds the audio."""
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice)
                )
            ),
        )
        response = call_gemini(
            "text-to-speech",
            lambda: self.client.models.generate_content(
                model=self.model, contents=text, config=config
            ),
            model=self.model,
            kind="tts",
        )
        try:
            blob = response.candidates[0].content.parts[0].inline_data
        except (AttributeError, IndexError, TypeError) as exc:
            raise MultimodalUnavailableError("Gemini text-to-speech returned no audio.") from exc
        return SpeechAudio(audio_to_wav(blob.data, blob.mime_type or ""), "gemini")


def build_text_to_speech(settings: Settings) -> TextToSpeech:
    """The text-to-speech model for `llm_provider`. Gemini TTS needs api_version="v1beta"."""
    fake = FakeTextToSpeech()
    if settings.llm_provider == "fake":
        return fake
    if settings.llm_provider == "gemini":
        client = gemini_client(settings, api_version="v1beta")
        return GeminiTextToSpeech(client, settings.tts_model, settings.tts_voice)
    folder = (data_dir_or_none(settings) or Path("data")) / "recordings" / "tts"
    return RecordedTextToSpeech(settings.tts_model, settings.tts_voice, folder, fake)


# ---- FastAPI dependencies: one model per configuration, built on first use ----

_models: dict[tuple[Any, ...], Any] = {}


def _cached[T](kind: str, settings: Settings, build: Callable[[Settings], T]) -> T:
    key = (kind, settings.llm_provider, settings.data_dir, settings.vision_model,
           settings.stt_model, settings.tts_model, settings.tts_voice)  # fmt: skip
    if key not in _models:
        _models[key] = build(settings)
    return _models[key]


def get_vision_model(settings: Annotated[Settings, Depends(get_settings)]) -> VisionModel:
    """FastAPI dependency: the vision model."""
    return _cached("vision", settings, build_vision_model)


def get_speech_to_text(settings: Annotated[Settings, Depends(get_settings)]) -> SpeechToText:
    """FastAPI dependency: the speech-to-text model."""
    return _cached("stt", settings, build_speech_to_text)


def get_text_to_speech(settings: Annotated[Settings, Depends(get_settings)]) -> TextToSpeech:
    """FastAPI dependency: the text-to-speech model."""
    return _cached("tts", settings, build_text_to_speech)
