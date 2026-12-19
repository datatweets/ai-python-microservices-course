"""Stream a raw PCM16 file to the audio WebSocket and print every reply.

Usage (with the API running via `make run`):
    uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm
    uv run python -m scripts.send_audio voice.pcm --chunk-bytes 16000 --realtime

The file must be raw PCM16, mono, 16 kHz (no WAV header). Each binary frame is one chunk;
after the last chunk we send {"type": "end"} and wait for {"type": "complete", ...}.
"""

from __future__ import annotations

import argparse
import json
import time
import uuid
from pathlib import Path

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

DEFAULT_SERVER = "ws://localhost:8000"
BYTES_PER_SECOND = 16_000 * 2  # 16 kHz * 2 bytes per sample


def parse_args() -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pcm_file", type=Path, help="raw PCM16 mono 16 kHz file")
    parser.add_argument("--server", default=DEFAULT_SERVER, help="base ws:// URL of the API")
    parser.add_argument("--inspection-id", default=str(uuid.uuid4()))
    parser.add_argument("--chunk-bytes", type=int, default=16_000, help="bytes per frame")
    parser.add_argument("--realtime", action="store_true", help="pause like a live microphone")
    return parser.parse_args()


def main() -> int:
    """Send the file chunk by chunk and print the server's acks."""
    args = parse_args()
    audio = args.pcm_file.read_bytes()
    url = f"{args.server}/ws/v1/inspections/{args.inspection_id}/audio"
    print(f"Sending {len(audio)} bytes ({len(audio) / BYTES_PER_SECOND:.2f} s) to {url}")

    with connect(url) as ws:
        try:
            for start in range(0, len(audio), args.chunk_bytes):
                chunk = audio[start : start + args.chunk_bytes]
                ws.send(chunk)  # bytes -> a binary frame
                print("  <-", ws.recv())  # wait for the ack: simple backpressure
                if args.realtime:
                    time.sleep(len(chunk) / BYTES_PER_SECOND)
            ws.send(json.dumps({"type": "end"}))  # str -> a text frame
            print("  <-", ws.recv())
        except ConnectionClosed as closed:
            print(f"Server closed the socket: code={closed.rcvd.code if closed.rcvd else '?'}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
