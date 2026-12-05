# Lab 2.1: Flatten and sanitize legacy data

**Goal:** turn 300 legacy work orders into lean, redacted Markdown documents, read in keyset batches · **Time:** 40 min · **Files you'll edit:** `app/ingest/flatten.py`, `app/ingest/redact.py`

## What you'll build

The first step of the ingest pipeline. A generator reads the legacy SQLite database in batches with keyset pagination. Each work order, with its notes and parts, becomes one Markdown document with lean metadata. Then a redactor removes secrets and personal data from the text, and counts what it removed.

Work order SR-001037 after this lab:

```text
# Work order SR-001037
Equipment: RX-300 serial NW-LLWLAWYZ, firmware 5.0.2
Site: SITE-0016
Opened: 2026-06-20, closed: 2026-06-22, status: closed
Symptom: SYNC_LOSS: Lost GNSS timing after lightning nearby, holdover running, E-45 active
Root cause: GNSS surge arrestor failed after lightning
Resolution: Replaced GNSS surge arrestor NW-SA-GPS at the cable entry; reference locked after 12 min
Parts used: NW-SA-GPS GNSS surge arrestor x1

Notes:
- 2026-06-20: Arrived on site. Send the report to [EMAIL] and copy [NAME]. - [NAME]
- 2026-06-20: Night shift contact is [NAME], mobile [PHONE].
- 2026-06-20: Firmware is 5.0.2. No upgrade needed today.
```

## Before you start

- [ ] You've read [Lesson 2.1](../../lessons/01-tables-to-documents.md) and [Lesson 2.2](../../lessons/02-redaction.md).
- [ ] You're in `classes/2-vector-search/start`, and `make setup` has run. Search for `TODO(lab2.1)`: there are four markers in two files.
- [ ] No database needed: this lab reads the SQLite file in `../../../data/legacy/` and a small in-memory copy that the tests build.
- [ ] Already given, so read them: `WORK_ORDER_SELECT` (the column allowlist), `load_notes`, `load_parts` and `iter_work_order_documents` in `flatten.py`, and `RedactionResult` and `add_counts` in `redact.py`.

Run `make lab N=1` now. All 17 tests fail with `NOT DONE YET`.

> **Why the format is so strict.** The Gemini vectors shipped in `data/embeddings/` were made from the reference text. They're matched by a hash of the text, so your documents must be the same **byte for byte** to reuse them. The docstring of `flatten_work_order` shows the exact format, and the tests check it. If you're unsure, paste the answer: the point of the lab is the ideas, not the spaces.

## Steps

### Step 1: Read work orders in keyset batches

In `app/ingest/flatten.py`, find `# TODO(lab2.1): Read work orders in keyset batches.` Write `iter_work_orders(conn, batch_size)` as a generator: run `WORK_ORDER_SELECT` plus a `WHERE ... > ? ORDER BY ... LIMIT ?` clause, yield each non-empty batch as a list, and move `last_id` on.

<details><summary>Hint</summary>

The TODO comment gives you the SQL tail. Start with `last_id = 0` and loop with `while True:`. Run the query with `(last_id, batch_size)` and call `.fetchall()`. If the list is empty, `return` (that ends a generator). Otherwise `yield rows`, then set `last_id = rows[-1]["work_order_id"]`. Rows are `sqlite3.Row`, so you read columns by name.
</details>

Check:

```bash
uv run pytest -m lab2_1 -k iter_work_orders
```

```text
3 passed, 96 deselected
```

### Step 2: Flatten one work order

In the same file, find `# TODO(lab2.1): Build the documented text and metadata.` Build the list of lines shown in the docstring, join them with `"\n"`, and return a `SourceDocument`.

The rules, from the docstring:

- Dates are the first 10 characters of a timestamp: `row["opened_at"][:10]`.
- Write `, closed: <date>` only when `closed_at` is set. Four work orders are still open.
- Write `Root cause:`, `Resolution:` and `Parts used:` only when there's something to write.
- A part looks like `NW-SA-GPS GNSS surge arrestor x1` (number, description, `x` and quantity). Join several parts with `"; "`.
- The notes block is a blank line, `Notes:`, then one `- <date>: <body>` line per note.
- `metadata` has exactly the six `ALLOWED_METADATA` keys. `created_at` is the full `opened_at` timestamp.

<details><summary>Hint</summary>

Build a `lines` list with the five lines every work order has, then `append` the optional ones. For the "Opened" line, build the string first: `opened = f"Opened: {row['opened_at'][:10]}"`, then add `f", closed: {row['closed_at'][:10]}"` if `row["closed_at"]`, then `f"{opened}, status: {row['status']}"`. For the notes, `lines += ["", "Notes:"] + [...]` with a list comprehension. Read only from `row`, `notes` and `parts`: they already hold just the allowlisted columns.
</details>

<details><summary>Show the answer</summary>

```python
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
```
</details>

Check:

```bash
uv run pytest -m lab2_1 -k test_flatten
```

```text
5 passed, 94 deselected
```

`test_flatten_text_matches_the_documented_format` compares your text with the expected text. If it fails, pytest shows the lines that differ, with `-` for expected and `+` for yours.

### Step 3: Write the redaction rules

**Past 10:15?** Paste this step's answer (below) and go on to Step 4. The rules must match the reference exactly anyway.

In `app/ingest/redact.py`, find `# TODO(lab2.1): Return the redaction rules.` Return a tuple of `(tag, re.compile(...), replacement)` rules in the order from Lesson 2.2: four secret rules, then email, IP, phone and street address. The function has `@lru_cache`, so the patterns are compiled once.

The TODO comment gives you the first secret rule in full, and the IP, phone and address patterns too: those three are long, and reading them is the lesson, not typing them. You write the other three secret rules and the email rule, and put all eight in order.

<details><summary>Hint</summary>

Copy the first rule's shape for `snmp community` and for `api_key` / `token` / `secret` (that one keeps the label with `=`: `r"\g<key>=[SECRET]"`). A bare key is `nwk_live_` or `nwk_test_`, then 16 or more letters and digits, between word boundaries (`\b`), and its replacement is just `"[SECRET]"`. An email is word characters, dots, `+` or `-`, then `@`, then a domain with at least one dot: `[\w.+-]+@[\w-]+(?:\.[\w-]+)+`, between `\b`s. The IP, phone and address rules use the patterns from the TODO, with `"[IP]"`, `"[PHONE]"` and `"[ADDRESS]"` as replacements.
</details>

<details><summary>Show the answer</summary>

The redacted text must match the shipped chunks, so this answer is the reference.

```python
    return (
        (
            SECRET,
            re.compile(r"(?i)\b(?P<key>password|passwd|pwd)\s*[:=]\s*\S+"),
            r"\g<key>: [SECRET]",
        ),
        (SECRET, re.compile(r"(?i)\b(?P<key>snmp community)\s*[:=]\s*\S+"), r"\g<key>: [SECRET]"),
        (
            SECRET,
            re.compile(r"(?i)\b(?P<key>api[_-]?key|token|secret)\s*[:=]\s*\S+"),
            r"\g<key>=[SECRET]",
        ),
        (SECRET, re.compile(r"\bnwk_(?:live|test)_[A-Za-z0-9]{16,}\b"), "[SECRET]"),
        (EMAIL, re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), "[EMAIL]"),
        (
            IP,
            re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"),
            "[IP]",
        ),
        (
            PHONE,
            re.compile(r"(?:\+1[ .-]?)?(?:\(\d{3}\)|\b\d{3})[ .-]?\d{3}[ .-]\d{4}\b"),
            "[PHONE]",
        ),
        (
            ADDRESS,
            re.compile(r"\b\d{1,5} (?:[A-Z][a-z]+ )+(?:Road|Street|Avenue|Lane|Drive|Way)\b"),
            "[ADDRESS]",
        ),
    )
```
</details>

Check: the tests need Step 4 too, so look at the rules directly:

```bash
uv run python -c "from app.ingest.redact import redaction_patterns; print([tag for tag, _, _ in redaction_patterns()])"
```

```text
['SECRET', 'SECRET', 'SECRET', 'SECRET', 'EMAIL', 'IP', 'PHONE', 'ADDRESS']
```

### Step 4: Apply the rules, then redact names

In the same file, find `# TODO(lab2.1): Apply the rules, then redact names.` Run every rule with `subn`, count per tag, then replace the known technician names with `[NAME]`.

<details><summary>Hint</summary>

Start with `counts: dict[str, int] = {}`. In the loop, `text, found = pattern.subn(replacement, text)`, and add `found` to `counts[tag]` only when it's more than 0. Three rules share the tag `SECRET`, so add, don't overwrite: `counts.get(tag, 0) + found`. For names: clean and sort them longest first (`sorted(..., key=len, reverse=True)`), so "Dana Whitfield-Smith" can't be half-matched by a shorter name. Join `re.escape(name)` with `"|"`, wrap it as `rf"\b(?:{alternatives})\b"`, and compile with `re.IGNORECASE`.
</details>

<details><summary>Show the answer</summary>

```python
    counts: dict[str, int] = {}
    for tag, pattern, replacement in redaction_patterns():
        text, found = pattern.subn(replacement, text)
        if found:
            counts[tag] = counts.get(tag, 0) + found
    names = sorted({name.strip() for name in known_names if name.strip()}, key=len, reverse=True)
    if names:
        alternatives = "|".join(re.escape(name) for name in names)
        name_pattern = re.compile(rf"\b(?:{alternatives})\b", re.IGNORECASE)
        text, found = name_pattern.subn(f"[{NAME}]", text)
        if found:
            counts[NAME] = found
    return RedactionResult(text=text, counts=counts)
```
</details>

Check:

```bash
uv run pytest -m lab2_1 -k "test_redact or no_leaks"
```

```text
8 passed, 91 deselected
```

`test_redact_writes_the_exact_replacement_texts` pins every replacement text, for example `token: abc` → `token=[SECRET]` and `PWD=hunter2` → `PWD: [SECRET]`. `test_real_legacy_database_has_no_leaks_after_redaction` is the sweep from Lesson 2.2: all 300 real work orders, searched for anything that still looks like an email, phone, IP, secret or technician name.

One more test checks Steps 2–4 together, against the real data:

```bash
uv run pytest -m lab2_1 -k shipped_chunks
```

```text
1 passed, 98 deselected
```

`test_your_work_orders_match_the_shipped_chunks` flattens and redacts all 300 work orders and compares each one with its chunk in `data/embeddings/chunks.jsonl`. Lab 2.2 reuses the shipped Gemini vectors only if they're the same, byte for byte. A small difference shows as the first line that differs, yours on the left:

```text
E   AssertionError: wo-sr-001091: your document differs from the shipped chunk (left: yours, right: shipped), so its shipped vector can't be reused. Fix flatten or redact.
...
E     At index 3 diff: 'Opened: 2026-11-03, closed: , status: open' != 'Opened: 2026-11-03, status: open'
```

## Check your work

```bash
make lab N=1
```

```text
====================== 17 passed, 82 deselected in 0.26s =======================
================================= Lab progress =================================
  ✔ Lab 2.1   17/17 passing
```

Then look at a real document. Save this as `scratch.py` in `start/` and run `uv run python scratch.py`:

```python
from pathlib import Path

from app.ingest.flatten import iter_work_order_documents, load_technician_names, open_legacy_db

conn = open_legacy_db(Path("../../../data/legacy/service_history.sqlite"))
counts: dict[str, int] = {}
docs = iter_work_order_documents(conn, known_names=load_technician_names(conn), redaction_counts=counts)
print(next(doc for doc in docs if doc.doc_id == "wo-sr-001037").text)
```

You get the SR-001037 document shown at the top of this page. Add `docs = list(docs)` before the `print` and `print(len(docs), counts)` after it, and you see every work order's redactions:

```text
300 {'EMAIL': 93, 'IP': 63, 'PHONE': 153, 'NAME': 546, 'ADDRESS': 46, 'SECRET': 27}
```

(Then change the `next(...)` line to search `docs`, which is now a list.) Device logs add more emails and IPs: `make index` reports the totals in Lab 2.3.

## Stretch goals (if you finish early)

- Add a rule for MAC addresses (`00:1A:2B:3C:4D:5E`) with the tag `MAC`. Write a test first. Note that it will change any chunk that contains one, so remove it before Lab 2.2's last step.
- How much smaller is a flattened document than "every column joined"? Count the characters of `SELECT * FROM work_orders` for SR-001037 against your document.
- Why do names come last in the order, and why longest first? Find a note where it matters.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| ``AssertionError: Use `yield` so iter_work_orders is a generator`` | You built a list and returned it | `yield rows` inside the loop |
| `AssertionError: Use WHERE id > last_id, not OFFSET` | `LIMIT ? OFFSET ?` paging | `WHERE wo.work_order_id > ? ORDER BY wo.work_order_id LIMIT ?` |
| `AssertionError: 7 rows in batches of 3 -> 3, 3, 1` with `assert [3, 3, 1, 0] == [3, 3, 1]` | You yield before checking for an empty result | Check `if not rows: return` first, then `yield rows` |
| The test run never finishes | `last_id` never changes, so the first batch repeats forever | `last_id = rows[-1]["work_order_id"]` after the `yield`; press Ctrl+C to stop |
| `AssertionError: Match the format in flatten_work_order's docstring exactly` with `+ 2026-03-10T08:40:00Z: Arrived on site.` | Full timestamps in the notes | `n['created_at'][:10]` |
| `AssertionError: Metadata keys must be exactly ('source_id', 'created_at', ...)` | An extra or missing metadata key | Exactly the six `ALLOWED_METADATA` keys |
| `AssertionError: assert {'SECRET': 0, ... 'PHONE': 0, ...} == {'EMAIL': 1}` | Tags with zero matches stored in `counts` | Add a tag only `if found:` |
| `AssertionError: Match names ignoring case` with `assert 2 == 3` | The name pattern is case-sensitive | `re.compile(..., re.IGNORECASE)` |
| `- Login from [IP] on firmware 4.2.1 ...` in an assert diff | The IP pattern also matches 3-part firmware versions | Exactly four parts: `(?:part\.){3}part` |
| `NOT DONE YET → TODO(lab2.1): Return the redaction rules.` | Step 3 isn't done; `redact()` calls it first | Write `redaction_patterns()` |
| `test_your_work_orders_match_the_shipped_chunks` fails with `At index 3 diff: 'Opened: ..., closed: , status: open' != ...` | A difference the small test database doesn't have: `, closed: ` written for an open work order | Write `, closed: ...` only `if row["closed_at"]` |
| The same test, with `[SECRET]`, `[PHONE]` or `[IP]` in the diff | A rule's pattern or replacement text differs from the reference | Compare with Step 3's answer; `test_redact_writes_the_exact_replacement_texts` names the rule |
