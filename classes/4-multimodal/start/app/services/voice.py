"""The voice pipeline's building blocks: WAV files, speech-to-text and text-to-speech.

    PCM16 chunks (WebSocket) -> AudioBuffer (Day 1) -> pcm_to_wav     (Lab 4.2)
    WAV -> transcribe -> Transcript                                       (Lab 4.2)
    DiagnosisResponse -> speech_text (given) -> speak -> WAV bytes        (Lab 4.2)

Audio for developers, in one paragraph: our microphone format is PCM16, mono, 16 kHz.
That is 16 000 numbers per second, each a 2-byte signed integer: 32 000 bytes per second.
Raw PCM has no header, so a receiver can't know the rate or the sample size; a WAV file
is the same samples with a 44-byte header that says so. Speech-to-text APIs want the
header (audio/wav), so we add it just before the call.
"""

from __future__ import annotations

import hashlib  # noqa: F401 (used in a TODO)
import io  # noqa: F401 (used in a TODO)
import wave  # noqa: F401 (used in a TODO)
from collections import OrderedDict
from collections.abc import MutableMapping

from app.errors import BadAudioError  # noqa: F401 (used in a TODO)
from app.models.diagnosis import DiagnosisResponse
from app.models.multimodal import Transcript
from app.services.audio import BYTES_PER_SAMPLE, SAMPLE_RATE_HZ, wav_info, wav_pcm  # noqa: F401
from app.services.multimodal import (  # noqa: F401 (some are used in a TODO)
    UNRECOGNIZED,
    SpeechToText,
    TextToSpeech,
    speech_key,
)
from app.services.rag import DECLINE_SUMMARY

NOTHING_HEARD = "Sorry, I could not hear a question. Please try again."
DEFAULT_MAX_WORDS = 40


class SpeechCache(OrderedDict[str, bytes]):
    """A small in-memory LRU: speech_key -> WAV. The same answer is only synthesized once."""

    def __init__(self, max_items: int = 256) -> None:
        super().__init__()
        self.max_items = max_items

    def __setitem__(self, key: str, value: bytes) -> None:
        super().__setitem__(key, value)
        self.move_to_end(key)
        while len(self) > self.max_items:
            self.popitem(last=False)


SPEECH_CACHE = SpeechCache()


def pcm_to_wav(pcm: bytes, rate: int = SAMPLE_RATE_HZ) -> bytes:
    """Wrap raw PCM16 mono samples in a WAV header."""
    # TODO(lab4.2): Write a WAV file in memory with the wave module.
    # Open a wave writer ("wb") on an io.BytesIO. Set 1 channel, a sample width of
    # BYTES_PER_SAMPLE (in BYTES: 2 = 16 bits) and a frame rate of `rate`, then write the
    # samples. In wave, a "frame" is one sample per channel: 2 bytes for our mono PCM16.
    # Return the buffer's bytes AFTER the writer closes: closing completes the header.
    raise NotImplementedError("TODO(lab4.2): Write a WAV file in memory with the wave module.")


def check_audio_format(wav: bytes) -> None:
    """Refuse anything but 16 kHz, mono, 16-bit PCM, before the paid call. Given."""
    info = wav_info(wav)
    if (info.sample_rate, info.channels, info.sample_width) != (SAMPLE_RATE_HZ, 1, 2):
        raise BadAudioError(
            f"Got {info.sample_rate} Hz, {info.channels} channel(s), "
            f"{info.sample_width * 8}-bit audio; we need 16000 Hz, mono, 16-bit PCM."
        )


def transcribe(wav: bytes, stt: SpeechToText) -> Transcript:
    """Check the audio format, send it to speech-to-text, and tidy up what came back."""
    check_audio_format(wav)  # given: a wrong format is refused before we pay for a call
    # TODO(lab4.2): Call speech-to-text and return a Transcript.
    # 1. Ask stt.transcribe(wav). Squeeze the text's whitespace to single spaces; if nothing
    #    is left, use UNRECOGNIZED.
    # 2. Return a Transcript: the text, the clip's duration (wav_info(wav).duration_seconds),
    #    the sha256 of the SAMPLES (wav_pcm, not the whole file: recorded STT is keyed by
    #    it), and the reply's model, provider and warnings.
    raise NotImplementedError("TODO(lab4.2): Call speech-to-text and return a Transcript.")


def speech_text(answer: DiagnosisResponse | None) -> str:
    """Given: what we say out loud. The summary only (steps stay on screen), or a short reply."""
    if answer is None:
        return NOTHING_HEARD
    if answer.status == "insufficient_evidence":
        return DECLINE_SUMMARY
    return answer.summary


def speak(
    text: str,
    tts: TextToSpeech,
    *,
    max_words: int = DEFAULT_MAX_WORDS,
    cache: MutableMapping[str, bytes] | None = None,
) -> bytes:
    """Speak at most `max_words` words; reuse the audio if we said exactly this before."""
    # TODO(lab4.2): Shorten, look in the cache, synthesize, remember.
    # 1. Keep at most max_words words of the text, joined by single spaces.
    # 2. Use SPEECH_CACHE unless a cache is passed in. The key is speech_key(...) of the TTS
    #    model, its voice and the SHORTENED text: another voice is another recording.
    # 3. Cached? Return those bytes. Else synthesize, store the WAV bytes, and return them.
    raise NotImplementedError("TODO(lab4.2): Shorten, look in the cache, synthesize, remember.")
