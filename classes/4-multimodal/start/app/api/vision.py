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
    # TODO(lab4.1): Read the upload, prepare it, check it, return the RackCheck.
    # 1. Lab 1.5's checks: read at most settings.max_image_bytes (413 above that), and raise
    #    UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.") when
    #    sniff_image_type finds no image (415).
    # 2. prepare_image, then check_rack (min_confidence from settings). Both block: Pillow is
    #    CPU work and the live model is an HTTP call. Run each with asyncio.to_thread.
    # 3. Log one "rack-check" line (verdict, provider, original vs sent bytes), then return it.
    raise NotImplementedError(
        "TODO(lab4.1): Read the upload, prepare it, check it, return the RackCheck."
    )
