"""verify-connection (one port, given) and verify-rack (every port, Lab 5.1).

Given code: the capstone puts Days 1-4 together. The upload checks are Lab 1.5's, the
image preparation is Lab 4.1's, and the answer is cited like Day 3's.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.config import Settings, get_settings
from app.errors import (
    NoWiringSpecError,
    UnknownPortError,
    UnsupportedMediaTypeError,
    problem_responses,
)
from app.logging import get_logger
from app.models.connections import ConnectionCheck, RackVerification
from app.models.inspection import EquipmentModel
from app.services.connections import (
    check_every_port,  # noqa: F401 (used in a TODO)
    compare_connection,
    find_box,
    get_port_model,
    look_at_rack,  # noqa: F401 (used in a TODO)
    observe_ports,
    overall_verdict,  # noqa: F401 (used in a TODO)
    pixel_box,
)
from app.services.media import read_limited, sniff_image_type
from app.services.multimodal import VisionModel, data_dir_or_none
from app.services.vision import prepare_image
from app.services.wiring import WiringSpec, load_wiring_specs

logger = get_logger(__name__)

router = APIRouter(tags=["vision"])

_specs: dict[Path | None, dict[str, WiringSpec]] = {}


def get_wiring_specs(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, WiringSpec]:
    """FastAPI dependency: the specs in data/wiring, read once per data folder."""
    data_dir = data_dir_or_none(settings)
    if data_dir not in _specs:
        _specs[data_dir] = load_wiring_specs(data_dir)
    return _specs[data_dir]


@router.post(
    "/api/v1/inspections/{inspection_id}/verify-connection",
    responses=problem_responses(413, 415, 422, 503),
    summary="Check one cable in a rack photo against the approved wiring spec",
)
async def verify_connection(
    inspection_id: UUID,
    file: Annotated[UploadFile, File(description="A PNG or JPEG photo of the rack")],
    model: Annotated[EquipmentModel, Form(description="The equipment in the photo")],
    port: Annotated[str, Form(min_length=1, max_length=20, description="e.g. Rx")],
    settings: Annotated[Settings, Depends(get_settings)],
    specs: Annotated[dict[str, WiringSpec], Depends(get_wiring_specs)],
    llm: Annotated[VisionModel, Depends(get_port_model)],
) -> ConnectionCheck:
    """Find the rule, read the photo, let the model say what it sees, let Python decide."""
    spec = specs.get(model.value)
    if spec is None:  # cheap checks first: a bad request never costs a model call
        raise NoWiringSpecError(f"No wiring spec for {model.value} in data/wiring.")
    rule = spec.rule_for(port)
    if rule is None:
        raise UnknownPortError(f"{model.value} has rules for: {', '.join(spec.ports)}.")
    data = await read_limited(file, settings.max_image_bytes)
    if sniff_image_type(data) is None:
        raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
    img = await asyncio.to_thread(prepare_image, data, settings.image_max_side)
    observations, reply = await asyncio.to_thread(observe_ports, img, llm, spec)
    verdict, observed, reason = compare_connection(rule, observations)
    result = ConnectionCheck(
        verdict=verdict,
        model=model,
        port=rule.port,
        expected=rule.expected,
        observed=observed,
        reason=reason,
        citation=spec.citation(rule),
        box=pixel_box(find_box(observations, rule.port), img),
        vision_model=reply.model,
        provider=reply.provider,
        warnings=reply.warnings,
    )
    logger.info(
        "verify-connection",
        extra={
            "fields": {
                "inspectionId": str(inspection_id),
                "port": rule.port,
                "verdict": verdict,
                "provider": reply.provider,
            }
        },
    )
    return result


@router.post(
    "/api/v1/inspections/{inspection_id}/verify-rack",
    responses=problem_responses(413, 415, 422, 503),
    summary="Check every port in a rack photo against the approved wiring spec",
)
async def verify_rack(
    inspection_id: UUID,
    file: Annotated[UploadFile, File(description="A PNG or JPEG photo of the rack")],
    model: Annotated[EquipmentModel, Form(description="The equipment in the photo")],
    settings: Annotated[Settings, Depends(get_settings)],
    specs: Annotated[dict[str, WiringSpec], Depends(get_wiring_specs)],
    llm: Annotated[VisionModel, Depends(get_port_model)],
) -> RackVerification:
    """One photo, one model call, every port of the spec: the model sees, Python decides."""
    spec = specs.get(model.value)
    if spec is None:
        raise NoWiringSpecError(f"No wiring spec for {model.value} in data/wiring.")
    data = await read_limited(file, settings.max_image_bytes)
    if sniff_image_type(data) is None:
        raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
    img = await asyncio.to_thread(prepare_image, data, settings.image_max_side)
    observations, reply = await asyncio.to_thread(look_at_rack, img, llm, spec, settings)
    checks = check_every_port(spec, observations, img)
    result = RackVerification(
        verdict=overall_verdict(checks),
        model=model,
        checks=checks,
        mismatched_ports=[check.port for check in checks if check.verdict == "possible_mismatch"],
        vision_model=reply.model,
        provider=reply.provider,
        warnings=reply.warnings,
    )
    logger.info(
        "verify-rack",
        extra={
            "fields": {
                "inspectionId": str(inspection_id),
                "verdict": result.verdict,
                "mismatched": result.mismatched_ports,
                "provider": reply.provider,
            }
        },
    )
    return result
