"""Lab 4.2: the voice pipeline (app/services/voice.py, app/api/voice.py)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import uuid
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.voice import VoiceServices, get_voice_services
from app.config import Settings
from app.errors import BadAudioError, LlmUnavailableError
from app.models.diagnosis import DiagnosisRequest
from app.services.audio import tone_wav, wav_file, wav_info
from app.services.cache import CacheOutcome
from app.services.multimodal import UNRECOGNIZED, FakeSpeechToText, build_speech_to_text
from app.services.voice import pcm_to_wav, speak, transcribe
from tests.fakes import (
    RecordingTextToSpeech,
    ScriptedSpeechToText,
    diagnosis_response,
    pcm_tone,
)

pytestmark = pytest.mark.lab4_2

VOICE_URL = f"/ws/v1/inspections/{uuid.uuid4()}/voice?model=SLR5500"
QUESTION = "The cooling fan stopped. What should I check first?"


# ---- pcm_to_wav ----


def test_pcm_to_wav_adds_a_44_byte_header_in_front_of_the_samples() -> None:
    pcm = pcm_tone(0.5)
    wav = pcm_to_wav(pcm)
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE", "Write it with the wave module"
    assert len(wav) == 44 + len(pcm) and wav[44:] == pcm, "Header (44 bytes), then the samples"


def test_pcm_to_wav_header_says_16_khz_mono_16_bit() -> None:
    with wave.open(io.BytesIO(pcm_to_wav(pcm_tone(1.0)))) as reader:
        found = (reader.getframerate(), reader.getnchannels(), reader.getsampwidth())
        assert found == (16_000, 1, 2), f"Got (rate, channels, bytes/sample) = {found}"
        assert reader.getnframes() == 16_000, "1 s of 16 kHz audio is 16 000 frames"
    with wave.open(io.BytesIO(pcm_to_wav(b"\x00\x00" * 24_000, rate=24_000))) as reader:
        assert reader.getframerate() == 24_000, "Use the rate argument for setframerate"


# ---- transcribe ----


def eight_bit_wav() -> bytes:
    """0.5 s of 16 kHz mono silence with 1-byte (8-bit) samples: the wrong sample width."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(1)
        writer.setframerate(16_000)
        writer.writeframes(b"\x80" * 8_000)
    return buffer.getvalue()


def test_transcribe_tidies_the_text_and_describes_the_clip() -> None:
    pcm = pcm_tone(1.5)
    transcript = transcribe(pcm_to_wav(pcm), ScriptedSpeechToText(f"  {QUESTION}   \n"))
    assert transcript.text == QUESTION, "Squeeze the spaces: ' '.join(reply.text.split())"
    assert transcript.duration_seconds == 1.5
    assert transcript.sha256 == hashlib.sha256(pcm).hexdigest(), (
        "sha256 of the PCM samples (no header): the same value the WebSocket reports"
    )
    assert (transcript.model, transcript.provider) == ("scripted-stt", "fake")


def test_transcribe_says_unrecognized_when_nothing_was_heard() -> None:
    transcript = transcribe(pcm_to_wav(pcm_tone(0.5)), ScriptedSpeechToText("   "))
    assert transcript.text == UNRECOGNIZED


def test_transcribe_rejects_audio_in_the_wrong_format() -> None:
    stt = ScriptedSpeechToText(QUESTION)
    with pytest.raises(BadAudioError):
        transcribe(tone_wav(0.5, rate=8_000), stt)  # 8 kHz telephone audio
    with pytest.raises(BadAudioError):
        transcribe(wav_file(pcm_tone(0.5), sample_rate=16_000, channels=2), stt)  # stereo
    with pytest.raises(BadAudioError):
        transcribe(eight_bit_wav(), stt)  # 16 kHz and mono, but 8-bit samples
    with pytest.raises(BadAudioError):
        transcribe(b"not a wav file at all", stt)
    assert stt.calls == 0, "Check the format BEFORE paying for a speech-to-text call"


# ---- speak ----


def test_speak_says_at_most_max_words() -> None:
    tts = RecordingTextToSpeech()
    long_answer = " ".join(f"word{n}" for n in range(60))
    wav = speak(long_answer, tts, max_words=40, cache={})
    assert wav_info(wav).sample_rate > 0, "Return the WAV bytes from tts.synthesize(...).wav"
    assert len(tts.texts[0].split()) == 40, "Keep spoken answers short: cost rule 5"


def test_speak_reuses_audio_for_the_same_text() -> None:
    tts = RecordingTextToSpeech()
    cache: dict[str, bytes] = {}
    first = speak("Refit the fan module until both tabs snap.", tts, cache=cache)
    second = speak("Refit the fan module until both tabs snap.", tts, cache=cache)
    assert first == second and len(tts.texts) == 1, "Cache by a hash of the text: synthesize once"
    speak("Clean the fan grill.", tts, cache=cache)
    assert len(tts.texts) == 2, "A different text is a different key"
    tts.voice = "Puck"
    speak("Clean the fan grill.", tts, cache=cache)
    assert len(tts.texts) == 3, "Another voice is another recording: speech_key(model, voice, text)"


# ---- The WebSocket ----


class FakeDiagnoser:
    """Stands in for /diagnose + cache: records requests, returns a fixed answer."""

    def __init__(self, error: Exception | None = None) -> None:
        self.requests: list[DiagnosisRequest] = []
        self.error = error

    def __call__(self, request: DiagnosisRequest) -> CacheOutcome:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return CacheOutcome(diagnosis_response(), "miss")


@pytest.fixture
def use_voice(app: FastAPI) -> Callable[..., FakeDiagnoser]:
    """Install fake ears, mouth and diagnosis; returns the diagnoser so tests can inspect it."""

    def install(stt: Any, *, error: Exception | None = None) -> FakeDiagnoser:
        diagnoser = FakeDiagnoser(error)
        services = VoiceServices(stt=stt, tts=RecordingTextToSpeech(), diagnose=diagnoser)
        app.dependency_overrides[get_voice_services] = lambda: services
        return diagnoser

    return install


def ask(client: TestClient, url: str, pcm: bytes) -> tuple[list[dict[str, Any]], int]:
    """Send the clip in 1 s frames, then "end"; return every message and the close code."""
    messages = []
    with client.websocket_connect(url) as ws:
        for start in range(0, len(pcm), 32_000):
            ws.send_bytes(pcm[start : start + 32_000])
            messages.append(ws.receive_json())
        ws.send_text(json.dumps({"type": "end"}))
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                messages.append(ws.receive_json())
    return messages, closed.value.code


def test_voice_socket_answers_a_spoken_question(client: TestClient, use_voice) -> None:  # noqa: ANN001
    diagnoser = use_voice(ScriptedSpeechToText(QUESTION))
    messages, code = ask(client, VOICE_URL, pcm_tone(2.0))
    kinds = [m["type"] for m in messages]
    assert kinds == ["ack", "ack", "complete", "answer"], f"Got {kinds}"
    answer = messages[-1]
    assert answer["transcript"]["text"] == QUESTION
    assert answer["answer"]["summary"] == "Refit the fan module until both tabs snap."
    assert answer["cache"] == "miss" and answer.get("audioBase64") is None
    assert diagnoser.requests[0].question == QUESTION
    assert diagnoser.requests[0].model.value == "SLR5500", "Use the ?model= query parameter"
    assert code == 1000, "Close normally (1000) after the answer"


def test_voice_socket_can_speak_the_answer(client: TestClient, use_voice) -> None:  # noqa: ANN001
    use_voice(ScriptedSpeechToText(QUESTION))
    messages, _ = ask(client, VOICE_URL + "&tts=true", pcm_tone(1.0))
    audio = messages[-1].get("audioBase64")
    assert audio, "With ?tts=true, add the spoken answer as audioBase64"
    assert base64.b64decode(audio)[:4] == b"RIFF", "audioBase64 is a Base64-encoded WAV file"


def test_voice_socket_does_not_diagnose_when_nothing_was_heard(
    client: TestClient,
    use_voice,  # noqa: ANN001
) -> None:
    diagnoser = use_voice(FakeSpeechToText())  # always "[unrecognized audio]"
    messages, code = ask(client, VOICE_URL + "&tts=true", pcm_tone(1.0))
    assert messages[-1]["type"] == "answer" and messages[-1]["answer"] is None
    assert messages[-1].get("audioBase64"), (
        "Still speak a short reply: speak(speech_text(answer), ...) handles answer=None"
    )
    assert messages[-1]["transcript"]["text"] == UNRECOGNIZED
    assert diagnoser.requests == [], "No question heard: don't spend tokens on /diagnose"
    assert code == 1000


def test_voice_socket_reports_an_upstream_failure(client: TestClient, use_voice) -> None:  # noqa: ANN001
    use_voice(ScriptedSpeechToText(QUESTION), error=LlmUnavailableError("Gemini timed out."))
    messages, code = ask(client, VOICE_URL, pcm_tone(1.0))
    assert messages[-1] == {
        "type": "error",
        "code": "upstream_unavailable",
        "detail": "Gemini timed out.",
    }, "Catch AppError and send error_for(exc)"
    assert code == 1011


def test_voice_socket_with_a_shipped_clip_in_recorded_mode(
    client: TestClient,
    use_voice,  # noqa: ANN001
    settings: Settings,
    course_data_dir: Path,
) -> None:
    clips = json.loads((course_data_dir / "audio" / "transcripts.json").read_text())["clips"]
    clip = clips[0]
    with wave.open(str(course_data_dir / "audio" / clip["file"])) as reader:
        pcm = reader.readframes(reader.getnframes())
    use_voice(build_speech_to_text(settings))  # recorded mode: transcripts.json by PCM sha256
    messages, _ = ask(client, VOICE_URL, pcm)
    transcript = messages[-1]["transcript"]
    assert transcript["provider"] == "recorded", (
        f"Recording miss: {transcript}. Send the PCM through pcm_to_wav unchanged."
    )
    assert transcript["text"] == clip["recorded"]["transcript"]
    assert messages[-2]["sha256"] == clip["pcmSha256"]
