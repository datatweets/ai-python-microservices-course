"""WS /ws/v1/inspections/{inspectionId}/voice: ask a question by voice, get the answer back.

The protocol starts exactly like Class 1's audio WebSocket (binary PCM16 frames, an ack
for each, then {"type":"end"} and {"type":"complete",...}). Then the server keeps the
socket open while it works, sends ONE more message, and closes with 1000:

    {"type": "answer", "transcript": {...}, "answer": {DiagnosisResponse} | null,
     "cache": "miss", "audioBase64": "UklGR..."}      (audioBase64 only with ?tts=true)

Query parameters: model=RX-200|RX-300|PX-50 (required), tts=true|false (default false).
Errors: {"type":"error","code":"bad_audio"|"upstream_unavailable",...}, then close.
"""

from __future__ import annotations

import asyncio  # noqa: F401 (used in a TODO)
import base64  # noqa: F401 (used in a TODO)
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query, WebSocket

from app.api.media import (
    CLOSE_NORMAL,
    CLOSE_TOO_BIG,
    CLOSE_UNSUPPORTED_DATA,
    check_audio_limits,
    is_end_message,
    send_message,
)
from app.config import Settings, get_settings
from app.db.connection import connect, unreachable_message
from app.errors import AppError, BadAudioError, KnowledgeStoreUnavailableError
from app.logging import get_logger
from app.middleware import bind_websocket_correlation_id
from app.models.common import CamelModel
from app.models.diagnosis import (  # noqa: F401 (used in a TODO)
    DiagnosisRequest,
    DiagnosisResponse,
)
from app.models.inspection import EquipmentModel
from app.models.media import AudioAck, AudioError
from app.models.multimodal import (  # noqa: F401
    CacheStatus,
    Transcript,
    VoiceAnswer,
    VoiceError,
)
from app.services.cache import CacheOutcome, cached_diagnose, get_tenant
from app.services.media import AudioBuffer
from app.services.multimodal import (
    UNRECOGNIZED,
    SpeechToText,
    TextToSpeech,
    get_speech_to_text,
    get_text_to_speech,
)
from app.services.voice import pcm_to_wav, speak, speech_text, transcribe  # noqa: F401

logger = get_logger(__name__)

router = APIRouter(tags=["voice"])

CLOSE_INTERNAL_ERROR = 1011  # RFC 6455: the server hit a problem it could not handle
MIN_QUESTION_CHARS = 5
MAX_QUESTION_CHARS = 500


@dataclass
class VoiceServices:
    """What the voice pipeline needs: ears, a mouth, and the (cached) diagnosis."""

    stt: SpeechToText
    tts: TextToSpeech
    diagnose: Callable[[DiagnosisRequest], CacheOutcome]


def diagnose_in_database(
    settings: Settings, tenant: str, request: DiagnosisRequest
) -> CacheOutcome:
    """/diagnose with its cache, on its own database connection (runs in a worker thread)."""
    try:
        conn = connect(settings.database_url)
    except psycopg.OperationalError as exc:
        raise KnowledgeStoreUnavailableError(unreachable_message(settings.database_url)) from exc
    with conn:
        return cached_diagnose(conn, settings, request, tenant)


def get_voice_services(
    settings: Annotated[Settings, Depends(get_settings)],
    stt: Annotated[SpeechToText, Depends(get_speech_to_text)],
    tts: Annotated[TextToSpeech, Depends(get_text_to_speech)],
    tenant: Annotated[str, Depends(get_tenant)],
) -> VoiceServices:
    """FastAPI dependency (tests replace it with fakes)."""
    return VoiceServices(stt=stt, tts=tts, diagnose=partial(diagnose_in_database, settings, tenant))


async def close_with(websocket: WebSocket, message: CamelModel, close_code: int) -> None:
    """Send one error message, then close the socket with a matching code."""
    await send_message(websocket, message)
    await websocket.close(code=close_code)


async def receive_audio(websocket: WebSocket, settings: Settings) -> AudioBuffer | None:
    """Given: Class 1's protocol. Returns the clip, or None if the socket was closed."""
    buffer = AudioBuffer()
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return None
        chunk = message.get("bytes")
        if chunk is not None:
            error = check_audio_limits(chunk, buffer, settings)
            if error is not None:
                await close_with(websocket, error, CLOSE_TOO_BIG)
                return None
            total = buffer.add(chunk)
            await send_message(websocket, AudioAck(seq=buffer.chunk_count, bytes_received=total))
        elif is_end_message(message.get("text")):
            await send_message(websocket, buffer.complete_message())
            return buffer
        else:
            error = AudioError(code="bad_message", detail='Send binary audio or {"type":"end"}.')
            await close_with(websocket, error, CLOSE_UNSUPPORTED_DATA)
            return None


def question_from(transcript: Transcript) -> str | None:
    """Given: the transcript as a question, or None if nothing usable was heard."""
    text = transcript.text.strip()
    if text == UNRECOGNIZED or len(text) < MIN_QUESTION_CHARS:
        return None
    return text[:MAX_QUESTION_CHARS]


def error_for(exc: AppError) -> tuple[VoiceError, int]:
    """Given: an error as a voice message and its close code."""
    if isinstance(exc, BadAudioError):
        return VoiceError(code="bad_audio", detail=exc.detail), CLOSE_UNSUPPORTED_DATA
    return VoiceError(code="upstream_unavailable", detail=exc.detail), CLOSE_INTERNAL_ERROR


@router.websocket(
    "/ws/v1/inspections/{inspection_id}/voice",
    dependencies=[Depends(bind_websocket_correlation_id)],
)
async def voice_question(
    websocket: WebSocket,
    inspection_id: UUID,
    settings: Annotated[Settings, Depends(get_settings)],
    voice: Annotated[VoiceServices, Depends(get_voice_services)],
    model: Annotated[EquipmentModel, Query(description="RX-200, RX-300 or PX-50")],
    tts: Annotated[bool, Query(description="also send the answer as speech")] = False,
) -> None:
    """Receive a spoken question, then reply with transcript, answer and (optional) audio."""
    await websocket.accept()
    buffer = await receive_audio(websocket, settings)
    if buffer is None:
        return
    try:
        transcript = await asyncio.to_thread(transcribe, pcm_to_wav(buffer.audio()), voice.stt)
        question = question_from(transcript)
        answer: DiagnosisResponse | None = None
        cache: CacheStatus = "bypass"
        if question is not None:
            request = DiagnosisRequest(inspection_id=inspection_id, model=model, question=question)
            outcome = await asyncio.to_thread(voice.diagnose, request)
            answer, cache = outcome.response, outcome.status
        audio_base64 = None
        if tts:
            wav = await asyncio.to_thread(
                speak, speech_text(answer), voice.tts, max_words=settings.tts_max_words
            )
            audio_base64 = base64.b64encode(wav).decode("ascii")
    except AppError as exc:
        message, code = error_for(exc)
        await close_with(websocket, message, code)
        return
    reply = VoiceAnswer(
        transcript=transcript, answer=answer, cache=cache, audio_base64=audio_base64
    )
    logger.info(
        "voice-answer",
        extra={"fields": {"provider": transcript.provider, "cache": cache, "tts": tts}},
    )
    await send_message(websocket, reply)
    await websocket.close(code=CLOSE_NORMAL)
