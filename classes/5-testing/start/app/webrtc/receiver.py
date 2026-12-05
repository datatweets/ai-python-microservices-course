"""Optional Lab 4.4: receive a browser's microphone over WebRTC and transcribe it.

WebSocket vs WebRTC, in one paragraph: a WebSocket is one TCP connection carrying
whatever bytes you send (Lab 4.2 sends PCM16 chunks). WebRTC splits the job in two.
**Signalling** is a normal HTTP request here: the browser POSTs an SDP "offer" (which
codecs, which network addresses) and we return an SDP "answer". **Media** then flows
directly over UDP (RTP, Opus at 48 kHz), with jitter buffers and packet-loss handling
built in: what you want for a technician on a weak mobile link.

    browser mic -> Opus/RTP -> aiortc track.recv() -> AudioFrame (48 kHz, stereo)
                -> AudioResampler(s16, mono, 16 kHz) -> PCM16 -> AudioBuffer (Class 1)
    browser sends "stop" on the data channel -> STT -> {"type":"transcript",...} back

aiortc is optional (`uv sync --group webrtc`), so it is imported inside the functions:
the app still starts without it.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
from dataclasses import dataclass, field
from typing import Any

from app.config import Settings
from app.logging import get_logger
from app.models.multimodal import WebRtcDescription
from app.services.audio import SAMPLE_RATE_HZ, wav_file
from app.services.media import AudioBuffer
from app.services.multimodal import UNRECOGNIZED, SpeechToText

logger = get_logger(__name__)

AIORTC_MISSING = "WebRTC needs the optional packages. Install them with: uv sync --group webrtc"


def aiortc_available() -> bool:
    """True if the optional aiortc package is installed."""
    return importlib.util.find_spec("aiortc") is not None


@dataclass(eq=False)
class WebRtcSession:
    """One browser connection: the peer connection, its audio, and the reader task."""

    pc: Any  # aiortc.RTCPeerConnection
    max_bytes: int
    buffer: AudioBuffer = field(default_factory=AudioBuffer)
    reader: asyncio.Task[None] | None = None


# Keep a reference to every live session, or Python may garbage-collect them mid-call.
SESSIONS: set[WebRtcSession] = set()


async def read_audio(track: Any, buffer: AudioBuffer, max_bytes: int) -> None:
    """Read audio frames until the track ends, as 16 kHz mono PCM16, into the buffer."""
    from aiortc.mediastreams import MediaStreamError
    from av.audio.resampler import AudioResampler

    resampler = AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE_HZ)
    while True:
        try:
            frame = await track.recv()
        except MediaStreamError:
            return
        for out in resampler.resample(frame):
            pcm = out.to_ndarray().tobytes()
            if buffer.total_bytes + len(pcm) > max_bytes:
                return
            buffer.add(pcm)


async def finish(session: WebRtcSession, channel: Any, stt: SpeechToText) -> None:
    """Given: stop reading, transcribe what we have, send it back on the data channel."""
    if session.reader is not None:
        session.reader.cancel()
    wav = wav_file(session.buffer.audio(), sample_rate=SAMPLE_RATE_HZ)
    try:
        reply = await asyncio.to_thread(stt.transcribe, wav)
        text, provider = (reply.text.strip() or UNRECOGNIZED), reply.provider
    except Exception as exc:  # report it to the browser instead of failing silently
        text, provider = f"[speech-to-text failed: {type(exc).__name__}]", "fake"
    message = {
        "type": "transcript",
        "text": text,
        "provider": provider,
        "durationSeconds": session.buffer.duration_seconds,
        "totalBytes": session.buffer.total_bytes,
        "sha256": session.buffer.sha256,
    }
    channel.send(json.dumps(message))
    logger.info(
        "webrtc-transcript", extra={"fields": {k: message[k] for k in message if k != "text"}}
    )


def attach_controls(session: WebRtcSession, stt: SpeechToText) -> None:
    """Given: the data channel ("stop" -> transcript) and clean-up when the call ends."""
    pc = session.pc

    @pc.on("datachannel")
    def on_datachannel(channel: Any) -> None:
        @channel.on("message")
        def on_message(message: Any) -> None:
            if message == "stop":
                asyncio.ensure_future(finish(session, channel, stt))

    @pc.on("connectionstatechange")
    async def on_state_change() -> None:
        if pc.connectionState in ("failed", "closed"):
            await close_session(session)


async def close_session(session: WebRtcSession) -> None:
    """Given: hang up and forget the session."""
    if session.reader is not None:
        session.reader.cancel()
    await session.pc.close()
    SESSIONS.discard(session)


async def close_new_sessions(known: set[WebRtcSession]) -> None:
    """Given: hang up every session not in `known`, e.g. the half-made one of a failed offer.

    Fine for a demo with one browser. A busy server would track the session per request.
    """
    for session in SESSIONS - known:
        await close_session(session)


async def accept_offer(
    offer: WebRtcDescription, stt: SpeechToText, settings: Settings
) -> WebRtcDescription:
    """Signalling: take the browser's SDP offer, start reading its audio, return our answer."""
    from aiortc import RTCPeerConnection, RTCSessionDescription

    pc = RTCPeerConnection()
    session = WebRtcSession(pc=pc, max_bytes=settings.max_audio_bytes)
    SESSIONS.add(session)
    attach_controls(session, stt)

    @pc.on("track")
    def on_track(track: Any) -> None:
        if track.kind == "audio":
            session.reader = asyncio.ensure_future(
                read_audio(track, session.buffer, session.max_bytes)
            )

    await pc.setRemoteDescription(RTCSessionDescription(sdp=offer.sdp, type=offer.type))
    await pc.setLocalDescription(await pc.createAnswer())
    return WebRtcDescription(sdp=pc.localDescription.sdp, type="answer")
