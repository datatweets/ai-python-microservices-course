"""POST /api/v1/diagnose: cited, step-by-step guidance, or a safe "not enough evidence"."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.errors import problem_responses
from app.logging import get_logger
from app.models.diagnosis import DiagnosisRequest, DiagnosisResponse
from app.services import rag  # noqa: F401 (used in a TODO)
from app.services.rag import DiagnosisPipeline, get_diagnosis_pipeline

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["diagnosis"])


# A plain `def`: the chain calls psycopg and (in gemini mode) a blocking HTTP client, so
# FastAPI runs it in the thread pool and the event loop stays free.
@router.post(
    "/diagnose",
    responses=problem_responses(422, 503),
    summary="Diagnose a problem from the manuals and service history, with citations",
)
def diagnose(
    body: DiagnosisRequest,
    pipeline: Annotated[DiagnosisPipeline, Depends(get_diagnosis_pipeline)],
) -> DiagnosisResponse:
    """Run the RAG chain, apply the guardrails and return cited steps (or decline)."""
    # TODO(lab3.2): Run the chain, check the answer, return the response.
    # 1. result = rag.invoke_chain(pipeline, body)        runs your chain (model errors -> 503)
    # 2. checked = rag.apply_guardrails(result, pipeline)  Lab 3.3's checks (skipped until done)
    # 3. response = rag.build_response(checked)
    # 4. Log one line, e.g. logger.info("diagnose", extra={"fields": {"status": ...,
    #    "provider": ..., "inputTokens": ..., "outputTokens": ...}}), then return the response.
    raise NotImplementedError("TODO(lab3.2): Run the chain, check the answer, return the response.")
