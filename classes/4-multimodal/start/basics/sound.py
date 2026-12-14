"""Lab 4.0, part 2: a sound is bytes too. Speech here is 16 kHz, mono, 16-bit PCM.

Try it in a Python shell (`uv run python`):

    from basics.sound import read_samples, seconds
    pcm = read_samples("q04-sensitivity")
    print(len(pcm), seconds(pcm))
"""

from __future__ import annotations

import wave
from pathlib import Path

from app.paths import find_data_dir

SAMPLE_RATE = 16_000  # samples per second
BYTES_PER_SAMPLE = 2  # PCM16: each sample is a 16-bit number, 2 bytes


def clip_path(name: str) -> Path:
    """A voice question from data/audio/, by its name without .wav."""
    return find_data_dir() / "audio" / f"{name}.wav"


def read_samples(name: str) -> bytes:
    """Only the samples of a WAV file: the raw PCM, without the header. Given code."""
    with wave.open(str(clip_path(name))) as reader:
        return reader.readframes(reader.getnframes())


def seconds(pcm: bytes, rate: int = SAMPLE_RATE) -> float:
    """How long the audio lasts, for mono PCM16 at this sample rate."""
    # TODO(lab4.0): Step 4.0.4: from bytes to samples, then from samples to seconds.
    raise NotImplementedError(
        "TODO(lab4.0): Step 4.0.4: from bytes to samples, then from samples to seconds."
    )
