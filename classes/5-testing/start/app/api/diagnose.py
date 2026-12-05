"""POST /api/v1/diagnose: cited, step-by-step guidance, or a safe "not enough evidence".

Class 4 puts the Redis semantic cache in front of the chain. The response headers say
what happened:
    X-Cache: hit-exact | hit-semantic | miss | bypass   (bypass = cache off or Redis down)
    X-Cache-Distance: 0.0412                            (semantic hits: how close)
    X-Cache-Saved-Tokens: 1987                          (hits: tokens we did not spend)
    Server-Timing: app;dur=7.3                          (milliseconds in this service)
Send X-Tenant-ID to keep one customer's cached answers away from another's.
"""

from __future__ import annotations

import time
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.errors import problem_responses
from app.logging import get_logger
from app.models.diagnosis import DiagnosisRequest, DiagnosisResponse
from app.services import rag  # noqa: F401 (used in a TODO)
from app.services.cache import CacheOutcome, DiagnosisCache, get_diagnosis_cache, run_with_cache
from app.services.rag import DiagnosisPipeline, get_diagnosis_pipeline

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["diagnosis"])


def answer_question(body: DiagnosisRequest, pipeline: DiagnosisPipeline) -> DiagnosisResponse:
    """Run the RAG chain, apply the guardrails and return cited steps (or decline)."""
    result = rag.invoke_chain(pipeline, body)
    checked = rag.apply_guardrails(result, pipeline)
    response = rag.build_response(checked)
    logger.info(
        "diagnose",
        extra={
            "fields": {
                "status": response.status,
                "provider": response.provider,
                "steps": len(response.steps),
                "inputTokens": response.usage.input_tokens,
                "outputTokens": response.usage.output_tokens,
                "warnings": len(response.warnings),
            }
        },
    )
    return response


def set_cache_headers(response: Response, outcome: CacheOutcome, started: float) -> None:
    """X-Cache and friends, so a client (or curl -i) can see what the cache did."""
    response.headers["X-Cache"] = outcome.status
    if outcome.distance is not None:
        response.headers["X-Cache-Distance"] = f"{outcome.distance:.4f}"
    if outcome.saved_tokens:
        response.headers["X-Cache-Saved-Tokens"] = str(outcome.saved_tokens)
    response.headers["Server-Timing"] = f"app;dur={(time.perf_counter() - started) * 1000:.1f}"


# A plain `def`: the chain calls psycopg, Redis and (in gemini mode) a blocking HTTP
# client, so FastAPI runs it in the thread pool and the event loop stays free.
@router.post(
    "/diagnose",
    responses=problem_responses(422, 503),
    summary="Diagnose a problem from the manuals and service history, with citations",
)
def diagnose(
    body: DiagnosisRequest,
    response: Response,
    pipeline: Annotated[DiagnosisPipeline, Depends(get_diagnosis_pipeline)],
    cache: Annotated[DiagnosisCache, Depends(get_diagnosis_cache)],
) -> DiagnosisResponse:
    """Answer from the cache when it is safe (Lab 4.3); otherwise run the RAG chain (Lab 3.2)."""
    started = time.perf_counter()
    outcome = run_with_cache(body, cache, lambda: answer_question(body, pipeline))
    set_cache_headers(response, outcome, started)
    logger.info(
        "diagnose-cache",
        extra={
            "fields": {
                "cache": outcome.status,
                "distance": outcome.distance,
                "savedTokens": outcome.saved_tokens,
                "ms": round((time.perf_counter() - started) * 1000, 1),
            }
        },
    )
    return outcome.response
