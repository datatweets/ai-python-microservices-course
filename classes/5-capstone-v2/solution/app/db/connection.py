"""Open a Postgres connection with pgvector support. Given code.

psycopg 3 is Python's Npgsql. `register_vector` teaches it the `vector` type, so you can
pass a numpy array as a query parameter and get one back from a SELECT.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

import psycopg
from fastapi import Depends
from pgvector.psycopg import register_vector

from app.config import Settings, get_settings
from app.errors import KnowledgeStoreUnavailableError

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
CONNECT_TIMEOUT_SECONDS = 3


def connect(database_url: str) -> psycopg.Connection:
    """Connect, make sure the vector extension exists, and register the vector type."""
    conn = psycopg.connect(database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)
    # With filters, an HNSW scan can return fewer than k rows. pgvector 0.8 can keep
    # scanning until it has k matching rows ("iterative scan").
    conn.execute("SET hnsw.iterative_scan = strict_order")
    return conn


def init_schema(conn: psycopg.Connection) -> None:
    """Create the knowledge tables and indexes if they don't exist yet."""
    conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))  # type: ignore[arg-type]
    conn.commit()


def hide_password(database_url: str) -> str:
    """The URL with its password replaced by ***, safe to show in errors and logs."""
    parts = urlsplit(database_url)
    if not parts.password:
        return database_url
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@", 1)
    return parts._replace(netloc=netloc).geturl()


def unreachable_message(database_url: str) -> str:
    """The 503 text: which database we tried (password hidden) and what to do next."""
    return (
        f"Could not connect to the knowledge database at {hide_password(database_url)}. "
        "Is it running? Try `make db-up`, or fix FIELDASSIST_DATABASE_URL."
    )


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> Iterator[psycopg.Connection]:
    """FastAPI dependency: one connection per request, closed when the request ends.

    A connection pool (psycopg_pool) is the production choice; one connection per
    request keeps today's code simple.
    """
    try:
        conn = connect(settings.database_url)
    except psycopg.OperationalError as exc:
        raise KnowledgeStoreUnavailableError(unreachable_message(settings.database_url)) from exc
    try:
        yield conn
    finally:
        conn.close()


def postgres_fix() -> str:
    """What to do when Postgres can't be reached. CI servers set CI=true (GitHub, ci-local)."""
    if os.environ.get("CI"):
        return "In CI: check the job's services: (pgvector) and env: (FIELDASSIST_DATABASE_URL)."
    return "Start it with `make db-up`."


def ping_database(database_url: str) -> bool:
    """True if Postgres answers `SELECT 1` (used by /health/ready)."""
    try:
        with psycopg.connect(database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS) as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False
