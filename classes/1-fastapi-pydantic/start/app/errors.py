"""One error format for the whole API: ProblemDetails (RFC 9457) as application/problem+json.

Code raises an `AppError` subclass; the handlers below turn it into a response.
That is the same idea as `app.UseExceptionHandler()` + `Results.Problem()` in ASP.NET Core.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.logging import get_logger
from app.middleware import CORRELATION_HEADER, get_correlation_id
from app.models.common import FieldError, ProblemDetails

PROBLEM_BASE_URL = "https://fielddx.example/problems/"
PROBLEM_MEDIA_TYPE = "application/problem+json"

# Where a value came from in a FastAPI validation error, e.g. ("body", "siteId").
REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}

logger = get_logger(__name__)


# ---- The error hierarchy: one subclass per error type in Lesson 1.5 (service contracts) ----


class AppError(Exception):
    """Base class for errors we expect. Subclasses set status, type_slug and title."""

    status: int = 500
    type_slug: str = "internal-error"
    title: str = "Something went wrong on our side"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.title
        super().__init__(self.detail)


class ValidationFailedError(AppError):
    """Input we could only check by hand (e.g. bad Base64), reported like a 422 field error."""

    status = 422
    type_slug = "validation-error"
    title = "Your request has invalid fields"


class UnknownSiteError(AppError):
    """The ACL does not know this site (it answered 404)."""

    status = 422
    type_slug = "unknown-site"
    title = "The site is not registered in the work-order system"


class PayloadTooLargeError(AppError):
    """An upload is bigger than the configured limit."""

    status = 413
    type_slug = "payload-too-large"
    title = "The upload is too large"


class UnsupportedMediaTypeError(AppError):
    """An upload is not one of the file types we accept."""

    status = 415
    type_slug = "unsupported-media-type"
    title = "This file type is not supported"


class UpstreamUnavailableError(AppError):
    """The ACL did not answer in time, even after retries."""

    status = 503
    type_slug = "upstream-unavailable"
    title = "The work-order system is not available right now"


# ---- Building responses ----


def build_problem(
    request: Request,
    *,
    status: int,
    type_slug: str,
    title: str,
    detail: str | None = None,
    errors: list[FieldError] | None = None,
) -> ProblemDetails:
    """Fill in a ProblemDetails body for this request (incl. its correlation id)."""
    return ProblemDetails(
        type=PROBLEM_BASE_URL + type_slug,
        title=title,
        status=status,
        detail=detail,
        instance=request.url.path,
        correlation_id=get_correlation_id(request),
        errors=errors,
    )


def problem_response(request: Request, problem: ProblemDetails) -> JSONResponse:
    """Send a ProblemDetails body as application/problem+json."""
    return JSONResponse(
        status_code=problem.status,
        content=problem.model_dump(mode="json", exclude_none=True),
        media_type=PROBLEM_MEDIA_TYPE,
        # The middleware can't add this header when an exception escapes, so add it here too.
        headers={CORRELATION_HEADER: get_correlation_id(request)},
    )


def field_path(loc: Sequence[str | int]) -> str:
    """Turn a validation error location into a camelCase path, e.g. "equipment.serialNumber"."""
    # TODO(lab1.4): Join the loc parts into a dotted camelCase path.
    # Example: ("body", "equipment", "serialNumber") -> "equipment.serialNumber",
    # ("body", "symptoms", 0) -> "symptoms[0]". Drop the first part if it is in REQUEST_PARTS.
    # Hint: str parts with "_" still need to_camel (from pydantic.alias_generators).
    raise NotImplementedError("TODO(lab1.4): Join the loc parts into a dotted camelCase path.")


# ---- Exception handlers (FastAPI calls these when an exception escapes an endpoint) ----


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    """AppError -> ProblemDetails with the error's own status and type."""
    problem = build_problem(
        request, status=exc.status, type_slug=exc.type_slug, title=exc.title, detail=exc.detail
    )
    return problem_response(request, problem)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic validation failure -> 422 ProblemDetails with an errors[] list."""
    # TODO(lab1.4): Return a 422 ProblemDetails with an errors list.
    # One FieldError per validation error.
    # exc.errors() is a list of dicts with "loc" and "msg". Use field_path(err["loc"]).
    # Copy handle_app_error: build_problem(...) then problem_response(...).
    # Use type_slug "validation-error" and detail "2 fields failed validation" (count them).
    raise NotImplementedError("TODO(lab1.4): Return a 422 ProblemDetails with an errors list.")


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Any other exception -> 500 ProblemDetails. The stack trace goes to the log, not the body."""
    # TODO(lab1.4): Log it, then return a 500 internal-error problem.
    # logger.exception("...") writes the stack trace to the log with the correlation id.
    # Never put str(exc) or a traceback in the body: it can leak internals to callers.
    raise NotImplementedError("TODO(lab1.4): Log it, then return a 500 internal-error problem.")


def register_error_handlers(app: FastAPI) -> None:
    """Tell FastAPI which handler to use for which exception type."""
    # Given: AppError subclasses (413, 415, 422 unknown-site, 503 ...) become ProblemDetails.
    app.add_exception_handler(AppError, handle_app_error)
    # TODO(lab1.4): Also register handle_validation_error and handle_unexpected_error.
    # RequestValidationError -> handle_validation_error, Exception -> handle_unexpected_error.
    pass  # until then, FastAPI uses its default 422 body and a plain-text 500


def problem_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI docs: say that these status codes return ProblemDetails (for generated clients)."""
    return {
        status: {"model": ProblemDetails, "content": {PROBLEM_MEDIA_TYPE: {}}}
        for status in statuses
    }
