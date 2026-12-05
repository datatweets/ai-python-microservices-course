"""Finish the voice clips that make_audio.sh spoke: WAV header, noise, transcripts.json.

    python3 data/scripts/audio_clips.py <folder with spoken .wav files> data/audio

Standard library only. Every output WAV is 16 kHz, mono, PCM16 with the plain 44-byte
header (Python's `wave` module), whatever extra chunks `afconvert` wrote. The noisy clip
gets seeded white noise and a 120 Hz hum, so it is the same on every run.

transcripts.json keeps a clip's `recorded` block (the trainer's real speech-to-text
answer) as long as the clip's PCM samples did not change.
"""

from __future__ import annotations

import array
import hashlib
import json
import math
import random
import sys
import wave
from pathlib import Path

RATE = 16_000

# id -> (equipment model, kind, the words spoken: must match make_audio.sh)
CLIPS = {
    "q01-fan-alarm": (
        "RX-200",
        "answerable",
        "The cooling fan on the amplifier stopped, and the fan light is blinking red. "
        "What should I check first?",
    ),
    "q02-gps-holdover": (
        "RX-300",
        "answerable",
        "The RX-300 lost its GPS reference. How long will it keep transmitting on its own?",
    ),
    "q03-hot-module": (
        "PX-50",
        "answerable",
        "The amplifier shelf is running hot, and only one module is affected. What should I do?",
    ),
    "q04-fan-torque": (
        "RX-200",
        "answerable",
        "What torque should I use on the fan mounting screws when I replace the PA fan?",
    ),
    "q05-storm-noisy": (
        "RX-200",
        "noisy",
        "Coverage dropped after a lightning storm, and the TX light is amber. "
        "What could cause it?",
    ),
    "q06-warranty-out-of-scope": (
        "RX-300",
        "out_of_scope",
        "What is the warranty period on an RX-300?",
    ),
}


def read_pcm(path: Path) -> bytes:
    """The PCM16 samples of a 16 kHz mono WAV (fails loudly on anything else)."""
    with wave.open(str(path), "rb") as wav:
        assert wav.getframerate() == RATE, f"{path.name}: {wav.getframerate()} Hz"
        assert wav.getnchannels() == 1 and wav.getsampwidth() == 2, f"{path.name}: not mono PCM16"
        return wav.readframes(wav.getnframes())


def add_noise(pcm: bytes, seed: int = 7) -> bytes:
    """White noise at about 10 dB below the speech, plus a mains-style 120 Hz hum."""
    samples = array.array("h", pcm)
    rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
    rng = random.Random(seed)
    noisy = array.array("h")
    for i, s in enumerate(samples):
        hum = 0.12 * rms * math.sin(2 * math.pi * 120 * i / RATE)
        value = s + rng.gauss(0.0, 0.3 * rms) + hum
        noisy.append(max(-32768, min(32767, int(value))))
    return noisy.tobytes()


def write_wav(path: Path, pcm: bytes) -> None:
    """A plain 16 kHz mono PCM16 WAV."""
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm)


def main(spoken_dir: Path, out_dir: Path) -> None:
    """Write the finished WAVs and transcripts.json."""
    index_path = out_dir / "transcripts.json"
    old = {}
    if index_path.exists():
        old = {c["id"]: c for c in json.loads(index_path.read_text(encoding="utf-8"))["clips"]}
    clips = []
    for clip_id, (model, kind, text) in CLIPS.items():
        pcm = read_pcm(spoken_dir / f"{clip_id}.wav")
        if kind == "noisy":
            pcm = add_noise(pcm)
        target = out_dir / f"{clip_id}.wav"
        write_wav(target, pcm)
        pcm_sha = hashlib.sha256(pcm).hexdigest()
        row = {
            "id": clip_id,
            "file": target.name,
            "model": model,
            "kind": kind,
            "spoken": text,
            "durationSeconds": round(len(pcm) / (RATE * 2), 2),
            "pcmSha256": pcm_sha,
        }
        previous = old.get(clip_id, {})
        if previous.get("pcmSha256") == pcm_sha and "recorded" in previous:
            row["recorded"] = previous["recorded"]
        clips.append(row)
        print(f"wrote {target.name} ({row['durationSeconds']} s, {kind})")
    doc = {
        "about": "Technician voice questions (16 kHz mono PCM16 WAV) made by "
        "data/scripts/make_audio.sh. spoken = the words the macOS voice said. "
        "recorded = the real Gemini speech-to-text answer (trainer, make record-multimodal), "
        "replayed offline and looked up by pcmSha256 (sha256 of the PCM samples, no header).",
        "sampleRate": RATE,
        "clips": clips,
    }
    index_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {index_path.name} ({len(clips)} clips)")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
