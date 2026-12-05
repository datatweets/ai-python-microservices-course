"""Optional Lab 4.4: the WebRTC receiver (app/webrtc/receiver.py).

Not part of `make check`. Run with `make webrtc-check` (it installs aiortc on first use).
"""

from __future__ import annotations

import asyncio
import fractions
import json
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi import FastAPI

pytest.importorskip("aiortc", reason="Optional Lab 4.4: run `make webrtc-check`")

import av  # noqa: E402
from aiortc import RTCPeerConnection, RTCSessionDescription  # noqa: E402
from aiortc.mediastreams import AudioStreamTrack, MediaStreamError  # noqa: E402

from app.services.media import AudioBuffer  # noqa: E402
from app.services.multimodal import get_speech_to_text  # noqa: E402
from app.webrtc.receiver import SESSIONS, close_session, read_audio  # noqa: E402
from tests.fakes import ScriptedSpeechToText  # noqa: E402

pytestmark = [pytest.mark.lab4_4, pytest.mark.webrtc]

FRAME_SAMPLES = 960  # 20 ms at 48 kHz, what a browser's Opus decoder hands aiortc


class BrowserLikeTrack:
    """A fake remote track: 48 kHz stereo s16 frames, then "the call ended"."""

    kind = "audio"

    def __init__(self, frames: int) -> None:
        self.frames, self.sent = frames, 0

    async def recv(self) -> av.AudioFrame:
        """The next 20 ms frame, or MediaStreamError when we are out of frames."""
        if self.sent >= self.frames:
            raise MediaStreamError
        t = (np.arange(FRAME_SAMPLES) + self.sent * FRAME_SAMPLES) / 48_000
        tone = (3000 * np.sin(2 * np.pi * 440 * t)).astype(np.int16)
        stereo = np.repeat(tone, 2).reshape(1, -1)  # packed s16: L R L R ...
        frame = av.AudioFrame.from_ndarray(stereo, format="s16", layout="stereo")
        frame.sample_rate = 48_000
        frame.pts = self.sent * FRAME_SAMPLES
        frame.time_base = fractions.Fraction(1, 48_000)
        self.sent += 1
        return frame


async def test_read_audio_turns_48k_stereo_into_16k_mono_pcm16() -> None:
    buffer = AudioBuffer()
    await read_audio(BrowserLikeTrack(frames=50), buffer, max_bytes=10_000_000)  # 1 s
    assert 30_000 <= buffer.total_bytes <= 32_000, (
        f"Got {buffer.total_bytes} bytes for 1 s. 16 kHz mono PCM16 is 32 000 bytes per second: "
        "AudioResampler(format='s16', layout='mono', rate=16000)."
    )
    assert buffer.total_bytes % 2 == 0, "PCM16 = 2 bytes per sample"


async def test_read_audio_returns_when_the_track_ends() -> None:
    buffer = AudioBuffer()
    await asyncio.wait_for(read_audio(BrowserLikeTrack(frames=5), buffer, 10_000_000), 5)
    assert buffer.chunk_count >= 1, "Each resampled frame goes into buffer.add(...)"


async def test_read_audio_stops_at_the_size_limit() -> None:
    buffer = AudioBuffer()
    await read_audio(BrowserLikeTrack(frames=500), buffer, max_bytes=8_000)
    assert 0 < buffer.total_bytes <= 8_000, "Stop before the buffer passes max_bytes"


@pytest.fixture
def http(app: FastAPI) -> httpx.AsyncClient:
    """An async client that calls the app in THIS event loop (aiortc runs here too)."""
    app.dependency_overrides[get_speech_to_text] = lambda: ScriptedSpeechToText("The fan stopped.")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_offer_endpoint_rejects_an_answer(http: httpx.AsyncClient) -> None:
    async with http:
        response = await http.post(
            "/api/v1/webrtc/offer", json={"sdp": "v=0 " * 5, "type": "answer"}
        )
    assert response.status_code == 422


async def offer_with_audio() -> tuple[RTCPeerConnection, Any]:
    """A 'browser': silence on an audio track plus a control data channel."""
    pc = RTCPeerConnection()
    pc.addTrack(AudioStreamTrack())
    channel = pc.createDataChannel("control")
    await pc.setLocalDescription(await pc.createOffer())
    return pc, channel


# An audio offer without ICE credentials: aiortc raises ValueError, we answer 422.
BROKEN_OFFER = "v=0\r\no=- 1 1 IN IP4 0.0.0.0\r\ns=-\r\nt=0 0\r\nm=audio 9 RTP/AVP 0\r\n"


async def test_offer_endpoint_answers_with_sdp(http: httpx.AsyncClient) -> None:
    pc, _ = await offer_with_audio()
    try:
        async with http:
            broken = await http.post(
                "/api/v1/webrtc/offer", json={"sdp": BROKEN_OFFER, "type": "offer"}
            )
            assert broken.status_code == 422, f"A broken SDP is the client's fault: {broken.text}"
            assert not SESSIONS, "A failed offer must not leave its peer connection behind"
            response = await http.post(
                "/api/v1/webrtc/offer",
                json={"sdp": pc.localDescription.sdp, "type": "offer"},
            )
        assert response.status_code == 200, response.text
        answer = response.json()
        assert answer["type"] == "answer" and "m=audio" in answer["sdp"]
    finally:
        await pc.close()
        for session in list(SESSIONS):
            await close_session(session)


async def test_audio_flows_and_stop_returns_a_transcript(http: httpx.AsyncClient) -> None:
    pc, channel = await offer_with_audio()
    opened, transcript = asyncio.Event(), asyncio.get_running_loop().create_future()
    channel.on("open", opened.set)
    channel.on("message", lambda message: transcript.set_result(json.loads(message)))
    try:
        async with http:
            response = await http.post(
                "/api/v1/webrtc/offer",
                json={"sdp": pc.localDescription.sdp, "type": "offer"},
            )
        await pc.setRemoteDescription(RTCSessionDescription(**response.json()))
        await asyncio.wait_for(opened.wait(), 15)
        await asyncio.sleep(1.0)  # about a second of audio flows over RTP
        channel.send("stop")
        message = await asyncio.wait_for(transcript, 15)
    finally:
        await pc.close()
        for session in list(SESSIONS):
            await close_session(session)
    assert message["type"] == "transcript" and message["text"] == "The fan stopped."
    assert message["totalBytes"] > 0, "No audio reached the AudioBuffer: check on('track')"
