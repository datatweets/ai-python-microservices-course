"""Ask the voice WebSocket a question from data/audio and print what comes back.

Usage (with the API running via `make run`):
    uv run python -m scripts.demo_voice q01-fan-seated q04-sensitivity
    uv run python -m scripts.demo_voice q05-storm-noisy --tts 0

Each clip is streamed as 1 s binary frames of PCM16 (what a phone app would send), then
{"type": "end"}. The spoken answer (with --tts 1) is saved as a WAV file you can play.
Each run uses a fresh tenant id (X-Tenant-ID), so the first answer is always a cache miss;
pass --tenant NAME to reuse one.
"""

from __future__ import annotations

import argparse
import base64
import json
import tempfile
import time
import uuid
import wave
from pathlib import Path

from websockets.sync.client import connect

from app.config import get_settings
from app.paths import find_data_dir

FRAME_BYTES = 32_000  # 1 s of 16 kHz mono PCM16


def ask(server: str, clip: dict, audio_dir: Path, tts: bool, out_dir: Path, tenant: str) -> None:
    """Stream one clip and print the transcript, the answer and the audio file."""
    with wave.open(str(audio_dir / clip["file"])) as reader:
        pcm = reader.readframes(reader.getnframes())
    url = (
        f"{server}/ws/v1/inspections/{uuid.uuid4()}/voice"
        f"?model={clip['model']}&tts={'true' if tts else 'false'}"
    )
    print(f"\n▶ {clip['id']} ({clip['model']}, {len(pcm) / 32_000:.1f} s, {clip['kind']})")
    print(f"  spoken:     {clip['spoken']}")
    started = time.perf_counter()
    with connect(url, max_size=None, additional_headers={"X-Tenant-ID": tenant}) as ws:
        for start in range(0, len(pcm), FRAME_BYTES):
            ws.send(pcm[start : start + FRAME_BYTES])
            ws.recv()  # the ack
        ws.send(json.dumps({"type": "end"}))
        complete = json.loads(ws.recv())
        reply = json.loads(ws.recv())
    ms = (time.perf_counter() - started) * 1000
    print(f"  complete:   {complete['totalBytes']} bytes, {complete['durationSeconds']} s")
    if reply["type"] == "error":
        print(f"  ✘ error:    {reply['code']}: {reply.get('detail')}")
        return
    transcript = reply["transcript"]
    print(f"  transcript: {transcript['text']}  [{transcript['provider']}]")
    answer = reply["answer"]
    if answer is None:
        print("  answer:     (nothing usable was heard)")
    else:
        print(f"  answer:     {answer['status']} [{answer['provider']}, cache {reply['cache']}]")
        print(f"              {answer['summary']}")
        for step in answer["steps"]:
            print(f"     {step['order']}. {step['action']}  {step['citations']}")
    if reply.get("audioBase64"):
        wav = base64.b64decode(reply["audioBase64"])
        path = out_dir / f"{clip['id']}-answer.wav"
        path.write_bytes(wav)
        with wave.open(str(path)) as reader:
            seconds = reader.getnframes() / reader.getframerate()
        print(f"  audio:      {path} ({len(wav)} bytes, {seconds:.1f} s; play: afplay {path})")
    print(f"  round trip: {ms:.0f} ms")


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clips", nargs="*", default=["q01-fan-seated"])
    parser.add_argument("--server", default="ws://localhost:8000")
    parser.add_argument("--tts", type=int, default=1, help="1 = ask for a spoken answer")
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "fielddx-voice")
    parser.add_argument("--tenant", default=f"demo-{uuid.uuid4().hex[:8]}", help="X-Tenant-ID")
    args = parser.parse_args()
    audio_dir = find_data_dir(get_settings()) / "audio"
    clips = {c["id"]: c for c in json.loads((audio_dir / "transcripts.json").read_text())["clips"]}
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"Tenant {args.tenant}")
    for name in args.clips:
        if name not in clips:
            print(f"✘ No clip {name!r}. Known: {', '.join(clips)}")
            return 1
        ask(args.server, clips[name], audio_dir, bool(args.tts), args.out, args.tenant)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
