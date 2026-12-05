"""Shared building blocks for every API model: camelCase JSON and ProblemDetails."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """Base model: snake_case in Python, camelCase on the wire, unknown fields rejected.

    Like `[JsonPropertyName]` on every property plus strict unknown-member
    handling in System.Text.Json, but set once for all models.
    """

    model_config = ConfigDict(
        alias_generator=to_camel,  # site_id <-> "siteId"
        populate_by_name=True,  # Python code may still use site_id=...
        serialize_by_alias=True,  # model_dump() / model_dump_json() write camelCase
        extra="forbid",  # a typo like "siteID" is an error, not silently ignored
    )


class FieldError(CamelModel):
    """One invalid field in a 422 response, e.g. `equipment.serialNumber`."""

    field: str
    message: str


class ProblemDetails(CamelModel):
    """RFC 9457 error body. ASP.NET Core returns the same shape from `Results.Problem()`."""

    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    correlation_id: str | None = None
    errors: list[FieldError] | None = None
