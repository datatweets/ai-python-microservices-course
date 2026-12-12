"""Lab 2.1: flatten the legacy database (keyset pagination) and redact before embedding.

The flatten tests use a small in-memory copy of the legacy schema (tests/fakes.py), so
they need no files. The last two tests run over the real data/legacy database if it exists.
"""

from __future__ import annotations

import inspect
import json
import re
import sqlite3

import pytest

from app.config import Settings
from app.ingest.flatten import (
    ALLOWED_METADATA,
    flatten_work_order,
    iter_work_order_documents,
    iter_work_orders,
    load_notes,
    load_parts,
    load_technician_names,
    open_legacy_db,
)
from app.ingest.redact import redact
from app.paths import DataDirNotFoundError, find_data_dir
from tests.fakes import make_legacy_db

pytestmark = pytest.mark.lab2_1

LEAK_PATTERNS = {
    "email": re.compile(r"[\w.]+@[\w-]+\.\w+"),
    "phone": re.compile(r"\d{3}[ .-]\d{4}\b"),
    "ip": re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
    "secret": re.compile(r"(?i)(password|community|api_key)\s*[:=]\s*(?!\[SECRET\])\S+|fdx_live_"),
}


def first_document(conn: sqlite3.Connection):  # noqa: ANN201 (a SourceDocument)
    """Flatten the first work order of the fixture database."""
    row = next(iter_work_orders(conn, batch_size=10))[0]
    ids = [row["work_order_id"]]
    return flatten_work_order(row, load_notes(conn, ids)[ids[0]], load_parts(conn, ids)[ids[0]])


# ---- iter_work_orders: keyset pagination ----


def test_iter_work_orders_is_a_lazy_generator() -> None:
    conn = make_legacy_db()
    queries: list[str] = []
    conn.set_trace_callback(queries.append)
    batches = iter_work_orders(conn, batch_size=3)
    assert inspect.isgenerator(batches), "Use `yield` so iter_work_orders is a generator"
    assert queries == [], "A generator should not query anything until someone asks for a batch"


def test_iter_work_orders_yields_every_row_once_in_id_order() -> None:
    conn = make_legacy_db(work_orders=7)
    batches = list(iter_work_orders(conn, batch_size=3))
    assert [len(batch) for batch in batches] == [3, 3, 1], "7 rows in batches of 3 -> 3, 3, 1"
    ids = [row["work_order_id"] for batch in batches for row in batch]
    assert ids == list(range(1001, 1008)), "Order by work_order_id and don't skip or repeat rows"
    empty = make_legacy_db(work_orders=0)
    assert list(iter_work_orders(empty, batch_size=5)) == [], "No rows -> no batches (not [[]])"


def test_iter_work_orders_uses_keyset_not_offset() -> None:
    conn = make_legacy_db(work_orders=7)
    queries: list[str] = []
    conn.set_trace_callback(queries.append)
    list(iter_work_orders(conn, batch_size=3))
    selects = [q for q in queries if q.lstrip().upper().startswith("SELECT")]
    assert selects, "iter_work_orders should run SELECT queries"
    assert all("OFFSET" not in q.upper() for q in selects), "Use WHERE id > last_id, not OFFSET"
    assert all("> " in q or ">" in q for q in selects), (
        "Each batch needs WHERE wo.work_order_id > ?"
    )
    assert len(selects) <= 4, "7 rows / batch 3 = 3 batches, plus at most one empty query to stop"


# ---- flatten_work_order: one lean document ----


def test_flatten_sets_ids_source_and_model() -> None:
    doc = first_document(make_legacy_db())
    assert doc.doc_id == "wo-sr-001001", "doc_id is 'wo-' + ticket_ref in lower case"
    assert doc.source == "work_order"
    assert doc.model == "SLR5500" and doc.version is None
    assert doc.title == "Work order SR-001001"


def test_flatten_keeps_only_lean_metadata() -> None:
    doc = first_document(make_legacy_db())
    assert set(doc.metadata) == set(ALLOWED_METADATA), (
        f"Metadata keys must be exactly {ALLOWED_METADATA}"
    )
    assert doc.metadata["source_id"] == "SR-001001"
    assert doc.metadata["created_at"] == "2026-03-10T08:00:00Z", "created_at is opened_at"


def test_flatten_text_matches_the_documented_format() -> None:
    doc = first_document(make_legacy_db())
    expected = (
        "# Work order SR-001001\n"
        "Equipment: SLR5500 serial 524TQK0042, firmware R02.07.00\n"
        "Site: SITE-0042\n"
        "Opened: 2026-03-10, closed: 2026-03-11, status: closed\n"
        "Symptom: FAN_FAIL: Fan 2 not spinning\n"
        "Root cause: Worn bearings\n"
        "Resolution: Replaced fan module 2\n"
        "Parts used: NW-FAN-5K SLR 5000 front fan module (stock) x1\n"
        "\n"
        "Notes:\n"
        "- 2026-03-10: Arrived on site. Called Dana Whitfield on (212) 555-0142.\n"
        "- 2026-03-10: RDAC alarm log clear after the fix; Status LED solid green."
    )
    assert doc.text == expected, (
        "Match the format in flatten_work_order's docstring exactly (the shipped vectors use it)"
    )


def test_flatten_open_work_order_has_no_closed_date() -> None:
    conn = make_legacy_db()
    conn.execute(
        "UPDATE work_orders SET status = 'open', closed_at = NULL WHERE work_order_id = 1001"
    )
    lines = first_document(conn).text.splitlines()
    assert lines[3] == "Opened: 2026-03-10, status: open", (
        "Leave out ', closed: ...' when closed_at is empty (like SR-001091 in the real data)"
    )


def test_flatten_leaves_out_bloat_and_personal_columns() -> None:
    doc = first_document(make_legacy_db())
    for leaked in ("1450 Quarry Road", "Ada Landlord", "BC-100", "86.0", "dana.whitfield@"):
        assert leaked not in doc.text, f"'{leaked}' comes from a column flatten must not read"


# ---- redact ----


def test_redact_emails() -> None:
    result = redact("Send it to dana.whitfield@northwind-fs.example today.")
    assert result.text == "Send it to [EMAIL] today."
    assert result.counts == {"EMAIL": 1}


def test_redact_phone_numbers_in_three_formats() -> None:
    for phone in ["(212) 555-0142", "212-555-0142", "+1 415 555 0117"]:
        result = redact(f"Call me on {phone} please.")
        assert result.text == "Call me on [PHONE] please.", f"{phone!r} should become [PHONE]"


def test_redact_ip_addresses_but_not_firmware_versions() -> None:
    result = redact("Login from 10.44.12.7 on firmware R02.07.00, serial 524TQK0042, SR-001042.")
    assert result.text == "Login from [IP] on firmware R02.07.00, serial 524TQK0042, SR-001042."


def test_redact_secrets_keep_their_label() -> None:
    text = (
        "password: Nw!site2024. SNMP community: nwpublic was default. "
        "Used api_key=fdx_live_0123456789abcdef0123 and fdx_test_ABCDEF1234567890XY."
    )
    result = redact(text)
    assert "Nw!site2024" not in result.text and "nwpublic" not in result.text
    assert "fdx_live_" not in result.text and "fdx_test_" not in result.text, (
        "Redact bare API keys too"
    )
    assert result.text.startswith("password: [SECRET] SNMP community: [SECRET] was default.")
    assert result.counts.get("SECRET") == 4


def test_redact_street_addresses() -> None:
    result = redact("Gate at 1450 Quarry Road, Harbor Point was locked.")
    assert result.text == "Gate at [ADDRESS], Harbor Point was locked."


def test_redact_known_names_and_count_everything() -> None:
    result = redact(
        "Called Dana Whitfield, then DANA WHITFIELD again; ask Dana Whitfield-Smith.",
        known_names=["Dana Whitfield", "Marcus Okafor"],
    )
    assert result.text.count("[NAME]") == 3, "Match names ignoring case"
    assert result.counts == {"NAME": 3}
    assert redact("Nothing to hide here.").counts == {}, "No matches -> empty counts"


def test_redact_writes_the_exact_replacement_texts() -> None:
    cases = {
        "password: Nw!site2024": "password: [SECRET]",
        "PWD=hunter2": "PWD: [SECRET]",
        "SNMP community: nwpublic": "SNMP community: [SECRET]",
        "token: abc": "token=[SECRET]",
        "api-key = k123": "api-key=[SECRET]",
        "fdx_live_0123456789abcdef": "[SECRET]",
        "ops@northwind-fs.example": "[EMAIL]",
        "10.44.12.7": "[IP]",
        "+1 415 555 0117": "[PHONE]",
        "1450 Quarry Road": "[ADDRESS]",
    }
    for raw, expected in cases.items():
        assert redact(f"Note: {raw} today").text == f"Note: {expected} today", (
            f"{raw!r} must become exactly {expected!r} (the shipped chunks use these texts)"
        )
    named = redact("Ask Dana Whitfield today", known_names=["Dana Whitfield"])
    assert named.text == "Ask [NAME] today"


def test_real_legacy_database_has_no_leaks_after_redaction(settings: Settings) -> None:
    try:
        data_dir = find_data_dir(settings)
    except DataDirNotFoundError:
        pytest.skip("The course data/ folder was not found")
    conn = open_legacy_db(data_dir / "legacy" / "service_history.sqlite")
    names = load_technician_names(conn)
    docs = list(iter_work_order_documents(conn, batch_size=64, known_names=names))
    assert len(docs) == 300, "The legacy DB has 300 work orders: one document each"
    for doc in docs:
        for kind, pattern in LEAK_PATTERNS.items():
            assert not pattern.search(doc.text), (
                f"{doc.doc_id} still contains a {kind}: fix redact()"
            )
        assert not any(name in doc.text for name in names), f"{doc.doc_id} still contains a name"


def test_your_work_orders_match_the_shipped_chunks(settings: Settings) -> None:
    try:
        data_dir = find_data_dir(settings)
    except DataDirNotFoundError:
        pytest.skip("The course data/ folder was not found")
    shipped_file = data_dir / "embeddings" / "chunks.jsonl"
    if not shipped_file.exists():
        pytest.skip("data/embeddings/chunks.jsonl is missing")
    rows = [json.loads(line) for line in shipped_file.read_text(encoding="utf-8").splitlines()]
    # Each work order is one shipped chunk: its heading is the section, the rest is the text.
    shipped = {
        row["doc_id"]: f"# {row['section']}\n{row['text']}"
        for row in rows
        if row["source"] == "work_order"
    }
    conn = open_legacy_db(data_dir / "legacy" / "service_history.sqlite")
    docs = list(iter_work_order_documents(conn, known_names=load_technician_names(conn)))
    assert sorted(doc.doc_id for doc in docs) == sorted(shipped), "One document per work order"
    for doc in docs:
        assert doc.text.splitlines() == shipped[doc.doc_id].splitlines(), (
            f"{doc.doc_id}: your document differs from the shipped chunk (left: yours, right: "
            "shipped), so its shipped vector can't be reused. Fix flatten or redact."
        )
