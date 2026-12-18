"""Lab 2.0: the same ten notes in Postgres, searched with pgvector.

Run it (with `make db-up` running):   uv run python -m basics.pg "repeater overheating"
"""

from __future__ import annotations

import sys

import numpy as np
import psycopg

from app.config import Settings
from app.db.connection import connect
from basics.notes import Note, load_notes, question_vector

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS basics_notes (
    chunk_id  text PRIMARY KEY,
    title     text NOT NULL,
    source    text NOT NULL,
    embedding vector(768) NOT NULL
)
"""


def save_notes(conn: psycopg.Connection, notes: tuple[Note, ...]) -> None:
    """Create the table and put the notes in it. Given code. Safe to run again."""
    conn.execute(CREATE_TABLE)
    for note in notes:
        conn.execute(
            """
            INSERT INTO basics_notes (chunk_id, title, source, embedding)
            VALUES (%(chunk_id)s, %(title)s, %(source)s, %(embedding)s)
            ON CONFLICT (chunk_id) DO UPDATE SET embedding = EXCLUDED.embedding
            """,
            {
                "chunk_id": note.chunk_id,
                "title": note.title,
                "source": note.source,
                "embedding": note.vector,
            },
        )
    conn.commit()


def nearest(
    conn: psycopg.Connection, question_vec: np.ndarray, k: int = 3, source: str | None = None
) -> list[tuple[str, float]]:
    """The k nearest notes as (title, cosine similarity), nearest first. Optionally one source."""
    where = "WHERE source = %(source)s" if source else ""
    rows = conn.execute(
        f"""
        SELECT title, 1 - (embedding <=> %(question)s) AS score
        FROM basics_notes
        {where}
        ORDER BY embedding <=> %(question)s
        LIMIT %(k)s
        """,  # type: ignore[arg-type]
        {"question": question_vec, "source": source, "k": k},
    ).fetchall()
    return [(title, float(score)) for title, score in rows]


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "repeater overheating"
    conn = connect(Settings().database_url)
    save_notes(conn, load_notes())
    for title, score in nearest(conn, question_vector(question)):
        print(f"{score:.2f}  {title}")
    conn.close()


if __name__ == "__main__":
    main()
