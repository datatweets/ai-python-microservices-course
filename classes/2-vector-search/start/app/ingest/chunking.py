"""Chunking by structure, content hashes, and the re-index plan.

A chunk is the unit we embed, search and cite. Good chunks follow the document's own
structure: one manual section (or a part of a long one), labeled with its heading path,
so a search result can say *where* the answer came from.
"""

from __future__ import annotations

import hashlib  # noqa: F401 (used in a TODO)
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import NamedTuple

from app.ingest.documents import Chunk, SourceDocument

# The shipped embeddings (data/embeddings/) were made with these settings.
# Change them and `make index EMBEDDER=precomputed` can't reuse the shipped vectors.
DEFAULT_MAX_CHARS = 1200
DEFAULT_OVERLAP = 150

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class Section(NamedTuple):
    """One heading's text: its heading path, e.g. ("5. Troubleshooting", "5.1 PA fan alarm")."""

    path: tuple[str, ...]
    body: str


# ---- Given helpers ----


def slugify(text: str) -> str:
    """ "5.1 PA fan alarm (PA_FAN_FAIL)" -> "5-1-pa-fan-alarm-pa-fan-fail"."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def make_chunk_id(doc_id: str, section: str, part: int) -> str:
    """A stable, readable id: the same document and section always give the same id."""
    return f"{doc_id}#{slugify(section)}#{part}"


def is_table(block: str) -> bool:
    """A Markdown table: every line starts with a pipe."""
    return all(line.lstrip().startswith("|") for line in block.splitlines())


def split_table(block: str, max_chars: int) -> list[str]:
    """Split a long table between rows, repeating the header rows in every piece.

    Without the header, a piece like "| E-41 | SYNC_LOSS | Major | ..." loses the
    meaning of its columns. This is the "hard table" in the RX-300 manual.
    """
    lines = block.splitlines()
    header, rows = lines[:2], lines[2:]
    pieces, current = [], list(header)
    for row in rows:
        if len(current) > 2 and len("\n".join([*current, row])) > max_chars:
            pieces.append("\n".join(current))
            current = list(header)
        current.append(row)
    pieces.append("\n".join(current))
    return pieces


def split_long_text(block: str, max_chars: int) -> list[str]:
    """Split a long paragraph or list by lines, and very long lines at spaces."""
    pieces, current = [], ""
    for line in block.splitlines():
        while len(line) > max_chars:
            cut = line.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            pieces.append(line[:cut])
            line = line[cut:].lstrip()
        if current and len(current) + 1 + len(line) > max_chars:
            pieces.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        pieces.append(current)
    return pieces


def split_blocks(body: str, max_chars: int) -> list[str]:
    """Split a section body at blank lines; split any block longer than max_chars."""
    blocks = [block.strip() for block in re.split(r"\n\s*\n", body) if block.strip()]
    out: list[str] = []
    for block in blocks:
        if len(block) <= max_chars:
            out.append(block)
        elif is_table(block):
            out.extend(split_table(block, max_chars))
        else:
            out.extend(split_long_text(block, max_chars))
    return out


def overlap_tail(previous: str, overlap: int) -> str:
    """The last ~`overlap` characters of the previous piece, starting at a word.

    Tables get no overlap: half a table row is noise, and split_table already repeats
    the header in every piece.
    """
    if overlap <= 0 or previous.rstrip().endswith("|"):
        return ""
    tail = previous[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail


# ---- Lab 2.2 ----


def split_sections(markdown: str) -> list[Section]:
    """Split Markdown at its headings. Each section keeps the path of headings above it."""
    # TODO(lab2.2): Split the text at its headings.
    # Walk the lines, track the heading path, and collect each section's body.
    # HEADING_RE.match(line) gives m[1] = "#", "##"... (level = len(m[1])) and m[2] = the title.
    # On a heading: save the section collected so far, then path = path[: level - 1] + [title].
    # Other lines go into the current body. A section is saved only if its body.strip() is
    # not empty. Text before the first heading gets the path () (an empty tuple).
    raise NotImplementedError("TODO(lab2.2): Split the text at its headings.")


def chunk_markdown(
    doc: SourceDocument, max_chars: int = DEFAULT_MAX_CHARS, overlap: int = DEFAULT_OVERLAP
) -> list[Chunk]:
    """Chunk a document by headings, then by size, keeping each chunk's section path."""
    # TODO(lab2.2): Pack each section into chunks.
    # For each section, pack its blocks into pieces of at most max_chars.
    # 1. section name = " > ".join(section.path), or doc.title when the path is empty.
    # 2. Pack split_blocks(section.body, max_chars) into pieces: add a block (joined with "\n\n")
    #    while the piece stays <= max_chars, otherwise start a new piece with that block.
    # 3. Every piece after the first starts with overlap_tail(previous_piece, overlap) + "\n\n"
    #    (skip it when the tail is ""). This keeps context that spans the cut.
    # 4. Chunk(chunk_id=make_chunk_id(doc.doc_id, name, part), doc_id, source, model, version,
    #    section=name, text=piece, metadata=doc.metadata). part counts 0, 1, 2... per section.
    raise NotImplementedError("TODO(lab2.2): Pack each section into chunks.")


def content_hash(chunk: Chunk) -> str:
    """sha256 (hex) of what we embed: the section and the text. Same content, same hash."""
    # TODO(lab2.2): Return the sha256 hex of section + text.
    # hashlib.sha256(...).hexdigest() of f"{chunk.section}\n{chunk.text}".
    # Encode the string to bytes first with .encode("utf-8").
    raise NotImplementedError("TODO(lab2.2): Return the sha256 hex of section + text.")


@dataclass
class ReindexPlan:
    """What `make index` must do to bring the database up to date."""

    insert: list[Chunk] = field(default_factory=list)  # new chunk ids
    update: list[Chunk] = field(default_factory=list)  # same id, different content hash
    delete: list[str] = field(default_factory=list)  # ids in the DB that are gone now
    unchanged: int = 0

    def summary(self) -> str:
        """One line for the console."""
        return (
            f"{len(self.insert)} to insert, {len(self.update)} to update, "
            f"{len(self.delete)} to delete, {self.unchanged} unchanged"
        )


def plan_reindex(existing_hashes: Mapping[str, str], chunks: Sequence[Chunk]) -> ReindexPlan:
    """Compare the DB (chunk_id -> content_hash) with fresh chunks: what changed?"""
    # TODO(lab2.2): Sort chunks into insert, update, delete.
    # Every chunk is an insert, an update or unchanged; then find the deletes.
    # - chunk_id not in existing_hashes                  -> insert
    # - in it, but existing_hashes[id] != content_hash() -> update
    # - otherwise                                        -> unchanged (just count it)
    # - ids in existing_hashes that no chunk has any more -> delete (sorted, for stable output)
    raise NotImplementedError("TODO(lab2.2): Sort chunks into insert, update, delete.")
