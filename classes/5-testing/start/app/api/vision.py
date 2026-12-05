"""POST /api/v1/inspections/{inspectionId}/rack-check: is this rack wired correctly?"""

from __future__ import annotations

import asyncio  # noqa: F401 (used in a TODO)
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile

from app.config import Settings, get_settings
from app.errors import UnsupportedMediaTypeError, problem_responses  # noqa: F401
from app.logging import get_logger
from app.models.multimodal import RackCheck
from app.services.media import read_limited, sniff_image_type  # noqa: F401 (used in a TODO)
from app.services.multimodal import VisionModel, get_vision_model
from app.services.vision import check_rack, prepare_image  # noqa: F401 (used in a TODO)

logger = get_logger(__name__)

router = APIRouter(tags=["vision"])


@router.post(
    "/api/v1/inspections/{inspection_id}/rack-check",
    responses=problem_responses(413, 415, 422, 503),
    summary="Check a rack photo for wiring faults (vision model)",
)
async def rack_check(
    inspection_id: UUID,
    file: Annotated[UploadFile, File(description="A PNG or JPEG photo of the rack")],
    settings: Annotated[Settings, Depends(get_settings)],
    llm: Annotated[VisionModel, Depends(get_vision_model)],
) -> RackCheck:
    """Read and check the photo like Lab 1.5's upload, prepare it, then ask the model."""
    data = await read_limited(file, settings.max_image_bytes)
    if sniff_image_type(data) is None:
        raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
    img = await asyncio.to_thread(prepare_image, data, settings.image_max_side)
    result = await asyncio.to_thread(
        check_rack, img, llm, min_confidence=settings.vision_min_confidence
    )
    logger.info(
        "rack-check",
        extra={
            "fields": {
                "inspectionId": str(inspection_id),
                "verdict": result.verdict,
                "confidence": result.confidence,
                "provider": result.provider,
                "originalBytes": img.original_bytes,
                "sentBytes": len(img.data),
                "sentSize": f"{img.width}x{img.height}",
            }
        },
    )
    return result
