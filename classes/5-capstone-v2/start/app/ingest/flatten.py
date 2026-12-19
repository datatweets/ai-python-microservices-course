"""Flatten the legacy service-history database into one lean document per work order.

The legacy schema is normalized and wide: six tables, 27 columns in `work_orders` alone,
most of them billing, ETL or CRM noise, plus personal data. Embedding all of it ("schema
bloat") makes search worse and leaks data. So we read only the columns we need
(an allowlist), join them into one readable Markdown document, and keep a few small
metadata fields for filtering and citations.

Large databases don't fit in memory, so we read in batches with keyset pagination and
hand documents on one at a time with generators.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

from app.ingest.documents import SourceDocument
from app.ingest.redact import add_counts, redact

# Only these metadata keys may leave the legacy DB (lean, PII-free, useful for filters).
ALLOWED_METADATA = ("source_id", "created_at", "model", "site_id", "symptom_code", "status")

# The allowlist of columns. Note what is NOT here: customer_contact, dispatch_notes
# (street addresses), billing and CRM columns, created_by user names...
WORK_ORDER_SELECT = """
SELECT wo.work_order_id, wo.ticket_ref, wo.site_id, wo.opened_at, wo.closed_at, wo.status,
       wo.symptom_code, wo.symptom_text, wo.root_cause, wo.resolution_text,
       e.model, e.serial_number, e.firmware_version
FROM work_orders AS wo
JOIN equipment AS e ON e.equipment_id = wo.equipment_id
"""


def open_legacy_db(path: Path) -> sqlite3.Connection:
    """Open the legacy SQLite file read-only, with rows you can index by column name."""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row  # row["ticket_ref"] instead of row[1]
    return conn


def iter_work_orders(
    conn: sqlite3.Connection, batch_size: int = 100
) -> Iterator[list[sqlite3.Row]]:
    """Yield work-order rows in batches, ordered by id, using keyset pagination."""
    query = WORK_ORDER_SELECT + "WHERE wo.work_order_id > ? ORDER BY wo.work_order_id LIMIT ?"
    last_id = 0
    while True:
        rows = conn.execute(query, (last_id, batch_size)).fetchall()
        if not rows:
            return
        yield rows
        last_id = rows[-1]["work_order_id"]


def load_notes(conn: sqlite3.Connection, ids: Sequence[int]) -> dict[int, list[sqlite3.Row]]:
    """Notes for a batch of work orders in one query (no N+1 queries), oldest first."""
    found: dict[int, list[sqlite3.Row]] = {work_order_id: [] for work_order_id in ids}
    if not ids:
        return found
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT work_order_id, created_at, body FROM work_order_notes "
        f"WHERE work_order_id IN ({marks}) ORDER BY work_order_id, created_at, note_id",
        list(ids),
    )
    for row in rows:
        found[row["work_order_id"]].append(row)
    return found


def load_parts(conn: sqlite3.Connection, ids: Sequence[int]) -> dict[int, list[sqlite3.Row]]:
    """Parts used for a batch of work orders in one query. Costs are left out on purpose."""
    found: dict[int, list[sqlite3.Row]] = {work_order_id: [] for work_order_id in ids}
    if not ids:
        return found
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT work_order_id, part_number, description, quantity FROM parts_used "
        f"WHERE work_order_id IN ({marks}) ORDER BY work_order_id, part_use_id",
        list(ids),
    )
    for row in rows:
        found[row["work_order_id"]].append(row)
    return found


def flatten_work_order(
    row: sqlite3.Row, notes: Sequence[sqlite3.Row], parts: Sequence[sqlite3.Row]
) -> SourceDocument:
    """Join one work order, its notes and its parts into one lean Markdown document.

    The text must look exactly like this (the shipped embeddings were made from it):

        # Work order SR-001042
        Equipment: SLR5500 serial 254ZNA3397, firmware R02.07.00
        Site: SITE-0042
        Opened: 2025-03-14, closed: 2025-03-15, status: closed
        Symptom: REF_LOSS: Lost the external 10 MHz reference after lightning
        Root cause: GPS surge arrestor failed after lightning          (only if not empty)
        Resolution: Replaced GPS surge arrestor ...                      (only if not empty)
        Parts used: NW-SA-GPS GPS surge arrestor (site reference) x1; ...  (only if any)

        Notes:                                                         (only if any)
        - 2025-03-14: Arrived on site. ...

    Dates are the first 10 characters of the timestamps. "closed: ..." is left out when
    closed_at is empty. Metadata keeps exactly the ALLOWED_METADATA keys.
    """
    ref = row["ticket_ref"]
    opened = f"Opened: {row['opened_at'][:10]}"
    if row["closed_at"]:
        opened += f", closed: {row['closed_at'][:10]}"
    lines = [
        f"# Work order {ref}",
        f"Equipment: {row['model']} serial {row['serial_number']}, "
        f"firmware {row['firmware_version']}",
        f"Site: {row['site_id']}",
        f"{opened}, status: {row['status']}",
        f"Symptom: {row['symptom_code']}: {row['symptom_text']}",
    ]
    if row["root_cause"]:
        lines.append(f"Root cause: {row['root_cause']}")
    if row["resolution_text"]:
        lines.append(f"Resolution: {row['resolution_text']}")
    if parts:
        used = "; ".join(f"{p['part_number']} {p['description']} x{p['quantity']}" for p in parts)
        lines.append(f"Parts used: {used}")
    if notes:
        lines += ["", "Notes:"] + [f"- {n['created_at'][:10]}: {n['body']}" for n in notes]
    metadata = {
        "source_id": ref,
        "created_at": row["opened_at"],
        "model": row["model"],
        "site_id": row["site_id"],
        "symptom_code": row["symptom_code"],
        "status": row["status"],
    }
    return SourceDocument(
        doc_id=f"wo-{ref.lower()}",
        source="work_order",
        model=row["model"],
        version=None,
        title=f"Work order {ref}",
        text="\n".join(lines),
        metadata=metadata,
    )


def load_technician_names(conn: sqlite3.Connection) -> list[str]:
    """Every technician's full name: the lookup list for name redaction."""
    return [row["full_name"] for row in conn.execute("SELECT full_name FROM technicians")]


def iter_work_order_documents(
    conn: sqlite3.Connection,
    *,
    batch_size: int = 100,
    known_names: Iterable[str] = (),
    redaction_counts: dict[str, int] | None = None,
) -> Iterator[SourceDocument]:
    """Flatten and redact every work order, one document at a time. Given code.

    Memory stays flat however big the database is: one batch of rows at a time.
    """
    names = list(known_names)
    for batch in iter_work_orders(conn, batch_size):
        ids = [row["work_order_id"] for row in batch]
        notes, parts = load_notes(conn, ids), load_parts(conn, ids)
        for row in batch:
            doc = flatten_work_order(row, notes[row["work_order_id"]], parts[row["work_order_id"]])
            cleaned = redact(doc.text, names)
            if redaction_counts is not None:
                add_counts(redaction_counts, cleaned.counts)
            yield doc.model_copy(update={"text": cleaned.text})
