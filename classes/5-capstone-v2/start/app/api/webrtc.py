"""Optional Lab 4.4: WebRTC signalling (POST /api/v1/webrtc/offer) and the demo page."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.config import Settings, get_settings
from app.errors import UpstreamUnavailableError, ValidationFailedError, problem_responses
from app.models.multimodal import WebRtcDescription
from app.paths import PROJECT_ROOT
from app.services.multimodal import SpeechToText, get_speech_to_text
from app.webrtc.receiver import (
    AIORTC_MISSING,
    SESSIONS,
    accept_offer,
    aiortc_available,
    close_new_sessions,
)

router = APIRouter(tags=["webrtc"])

DEMO_PAGE = PROJECT_ROOT / "static" / "webrtc.html"


class WebRtcUnavailableError(UpstreamUnavailableError):
    """The optional aiortc package is not installed."""

    title = "WebRTC is not available on this server"


@router.post(
    "/api/v1/webrtc/offer",
    responses=problem_responses(422, 503),
    summary="WebRTC signalling: send an SDP offer, get our SDP answer (optional Lab 4.4)",
)
async def webrtc_offer(
    body: WebRtcDescription,
    settings: Annotated[Settings, Depends(get_settings)],
    stt: Annotated[SpeechToText, Depends(get_speech_to_text)],
) -> WebRtcDescription:
    """Accept a browser's offer; its microphone audio then flows over UDP, not HTTP."""
    if body.type != "offer":
        raise ValidationFailedError('Send an SDP offer ("type": "offer").')
    if not aiortc_available():
        raise WebRtcUnavailableError(AIORTC_MISSING)
    known = set(SESSIONS)
    try:
        return await accept_offer(body, stt, settings)
    except Exception as exc:
        await close_new_sessions(known)  # don't leak a half-made peer connection
        if isinstance(exc, ValueError):  # aiortc's answer to an SDP it can't use
            raise ValidationFailedError(f"This SDP offer can't be used: {exc}") from exc
        raise


@router.get("/webrtc", include_in_schema=False)
async def webrtc_page() -> FileResponse:
    """The browser side of the demo: microphone -> WebRTC -> this service -> transcript."""
    return FileResponse(DEMO_PAGE, media_type="text/html")
