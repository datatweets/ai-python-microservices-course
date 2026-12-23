"""Lab 3.1: chunk a manual the LangChain way (headers first, then size).

Two splitters work as a team:
1. `MarkdownHeaderTextSplitter` cuts at `#` and `##` headings and records them in each
   piece's metadata ({"h1": "11. Maintenance ...", "h2": "11.9 Torque charts"}).
2. `RecursiveCharacterTextSplitter` cuts long sections to a maximum size. It tries
   paragraph breaks first, then line breaks, then spaces, and keeps some overlap.
`split_documents` copies each section's metadata onto all of its pieces, so a chunk
always knows which heading it came from (that is what makes it citable).

Day 2 wrote its own chunker (`app/ingest/chunking.py`); the shipped index uses that one.
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import (  # noqa: F401 (used in a TODO)
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from app.ingest.manuals import parse_front_matter

HEADERS_TO_SPLIT_ON = [("#", "h1"), ("##", "h2")]
DEFAULT_CHUNK_SIZE = 1200  # characters, the same budget as Day 2's chunker
DEFAULT_CHUNK_OVERLAP = 150


def split_manual(
    markdown: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Document]:
    """Split a manual's Markdown body into chunks that keep their heading metadata."""
    headers = MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS_TO_SPLIT_ON)
    sections = headers.split_text(markdown)
    sizer = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return sizer.split_documents(sections)


def section_path(metadata: dict[str, str]) -> str:
    """'11. SLR 5000 Series Maintenance ... > 11.9 Torque charts', like Day 2's section column."""
    return " > ".join(metadata[key] for _, key in HEADERS_TO_SPLIT_ON if key in metadata)


def split_manual_file(path: Path) -> list[Document]:
    """Read a manual (front matter + Markdown) and split it; doc_id and version go along."""
    fields, body = parse_front_matter(path.read_text(encoding="utf-8"))
    docs = split_manual(body)
    for doc in docs:
        doc.metadata.update(
            doc_id=fields.get("doc_id", path.stem),
            model=fields.get("model"),
            version=fields.get("version"),
            section=section_path(doc.metadata),
        )
    return docs
