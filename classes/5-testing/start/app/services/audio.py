"""Small audio helpers: read a WAV header, get its samples, make a test tone. Given code.

A WAV file is a 44-byte header (sample rate, channels, bits per sample) followed by raw
PCM samples. Our voice pipeline speaks one format everywhere: 16 kHz, mono, PCM16
(2 bytes per sample, little-endian), which is 32 000 bytes per second.
"""

from __future__ import annotations

import io
import math
import struct
import wave
from dataclasses import dataclass

from app.errors import BadAudioError
from app.services.media import BYTES_PER_SAMPLE, SAMPLE_RATE_HZ

__all__ = ["BYTES_PER_SAMPLE", "SAMPLE_RATE_HZ", "WavInfo", "tone_wav", "wav_info", "wav_pcm"]


@dataclass(frozen=True)
class WavInfo:
    """What a WAV header says about the audio that follows it."""

    sample_rate: int
    channels: int
    sample_width: int  # bytes per sample: 2 for PCM16
    frames: int  # samples per channel

    @property
    def duration_seconds(self) -> float:
        """Length of the clip, rounded to 2 decimals."""
        return round(self.frames / self.sample_rate, 2) if self.sample_rate else 0.0


def wav_info(wav: bytes) -> WavInfo:
    """Read the header of a WAV file. Anything that is not a WAV file gets a BadAudioError."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as reader:
            return WavInfo(
                reader.getframerate(),
                reader.getnchannels(),
                reader.getsampwidth(),
                reader.getnframes(),
            )
    except (wave.Error, EOFError, struct.error) as exc:
        raise BadAudioError(f"This is not a WAV file we can read ({exc}).") from exc


def wav_pcm(wav: bytes) -> bytes:
    """The raw PCM samples of a WAV file, without the header."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as reader:
            return reader.readframes(reader.getnframes())
    except (wave.Error, EOFError, struct.error) as exc:
        raise BadAudioError(f"This is not a WAV file we can read ({exc}).") from exc


def wav_file(pcm: bytes, *, sample_rate: int, channels: int = 1) -> bytes:
    """Wrap PCM16 samples in a WAV header (used by the TTS providers)."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(BYTES_PER_SAMPLE)
        writer.setframerate(sample_rate)
        writer.writeframes(pcm)
    return buffer.getvalue()


def tone_wav(seconds: float, *, frequency: float = 440.0, rate: int = SAMPLE_RATE_HZ) -> bytes:
    """A quiet sine tone as a WAV file: the fake text-to-speech "voice"."""
    count = int(seconds * rate)
    samples = (int(6000 * math.sin(2 * math.pi * frequency * n / rate)) for n in range(count))
    pcm = b"".join(struct.pack("<h", sample) for sample in samples)
    return wav_file(pcm, sample_rate=rate)
