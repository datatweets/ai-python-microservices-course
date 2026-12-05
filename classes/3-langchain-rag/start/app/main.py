"""App factory: builds the FastAPI app. Like Program.cs with `WebApplication.CreateBuilder()`.

Run it with `make run` (or `uv run fastapi dev app/main.py`), then open http://localhost:8000/docs.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.routing import APIRoute
from pydantic.alias_generators import to_camel

from app.api import diagnose, health, inspections, knowledge, media
from app.config import Settings, get_settings
from app.errors import register_error_handlers
from app.export_openapi import drop_null_options
from app.logging import configure_logging
from app.middleware import correlation_id_middleware
from app.tls import configure_tls

DESCRIPTION = """
Intake service for the **Field Diagnosis Assistant**. A field technician sends an
inspection (site, equipment, symptoms), optionally a rack photo or a voice question.
The service validates it, computes a priority and registers a work order with the
C# Anti-Corruption Layer (ACL). Errors use ProblemDetails (RFC 9457).

Class 2 adds the **knowledge index**: manuals, flattened work orders and device logs in
Postgres + pgvector, searched by meaning (and by words) at `POST /api/v1/knowledge/search`.

Class 3 adds **diagnosis**: `POST /api/v1/diagnose` runs a LangChain RAG chain (query
shaping, retrieval, a grounded prompt, structured output from Gemini) and returns cited,
step-by-step guidance, or declines when the evidence is not good enough.
"""


def operation_id(route: APIRoute) -> str:
    """Name each OpenAPI operation after its function, e.g. "createInspection".

    Generated C# clients turn it into a readable method: CreateInspectionAsync(...).
    """
    return to_camel(route.name)


def use_generator_friendly_openapi(app: FastAPI) -> None:
    """Serve (and export) the OpenAPI document with nullable unions simplified."""
    build_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        app.openapi_schema = drop_null_options(build_openapi())
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and wire up a new app. Tests call this to get a fresh, isolated app."""
    settings = settings or get_settings()
    configure_logging()
    # Trust the OS certificate store (corporate TLS inspection) before any HTTPS client exists.
    configure_tls(settings)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=DESCRIPTION,
        generate_unique_id_function=operation_id,
    )

    # Middleware wraps every HTTP request (ASP.NET: app.Use(...)).
    app.middleware("http")(correlation_id_middleware)
    # Exception handlers turn errors into ProblemDetails (ASP.NET: app.UseExceptionHandler()).
    register_error_handlers(app)
    # Routers group endpoints, like controllers or MapGroup() in minimal APIs.
    app.include_router(health.router)
    app.include_router(inspections.router)
    app.include_router(media.router)
    app.include_router(knowledge.router)
    app.include_router(diagnose.router)
    use_generator_friendly_openapi(app)
    return app


# uvicorn and `fastapi dev` look for a module-level variable called `app`.
app = create_app()
