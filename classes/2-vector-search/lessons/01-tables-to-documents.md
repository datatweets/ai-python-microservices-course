# Lesson 2.1: From tables to documents

> **In this lesson** you'll turn normalized legacy rows into one lean, readable document per work order, and read a large database in batches without running out of memory.
> **Time:** 15 min read + 5 min try-it · **You need:** Day 1 (or its starter), basic SQL

## Why this matters

The old service-history database knows that some SLR 5500 sites lost their external reference after storms, and what fixed it. But that knowledge is spread over six tables, and `work_orders` alone has 27 columns. A technician can't search that by meaning. We need **one document per work order** that a person (and an embedding model) can read. We also need to read the database in a way that still works when it holds millions of rows.

## The idea

**Flattening** means joining related rows (a work order, its notes, its parts) into one piece of text. We flatten into Markdown, because Lesson 2.3 splits Markdown by its headings.

**Schema bloat** is what happens when you embed every column "just in case". Most of the 27 columns are billing codes, ETL batch ids, CRM references, row versions and personal data. They add noise to search, and they leak data. So we use an **allowlist**: a fixed list of the columns we read. Everything else never leaves the database.

The legacy schema, and what we keep:

| Table | We read | We never read |
| --- | --- | --- |
| `work_orders` | `ticket_ref`, `site_id`, dates, `status`, `symptom_code`, `symptom_text`, `root_cause`, `resolution_text` | `customer_contact`, `dispatch_notes`, `billing_code`, `crm_case_ref`, `etl_batch_id`, `created_by`, … |
| `equipment` | `model`, `serial_number`, `firmware_version` | `asset_tag`, `purchase_order`, `warranty_code` |
| `work_order_notes` | `created_at`, `body` (redacted in Lesson 2.2) | `author_technician_id` |
| `parts_used` | `part_number`, `description`, `quantity` | `unit_cost`, `supplier_ref` |
| `sites`, `technicians` | nothing (only `site_id`, from `work_orders`) | street addresses, landlord contacts, names, phones, emails |

Each document also carries **lean metadata**: a few small, flat, safe fields that we filter and cite by. Ours are exactly `source_id`, `created_at`, `model`, `site_id`, `symptom_code` and `status` (`ALLOWED_METADATA` in `app/ingest/flatten.py`).

Here is the flattened text of work order SR-001037, before redaction:

```text
# Work order SR-001037
Equipment: SLR5500 serial 254ZNA3397, firmware R02.07.00
Site: SITE-0026
Opened: 2025-06-10, closed: 2025-06-12, status: closed
Symptom: REF_LOSS: Lost the external 10 MHz reference after lightning nearby, Reference LED off
Root cause: GPS surge arrestor on the site reference receiver failed after lightning
Resolution: Surge arrestor open circuit; fitted new NW-SA-GPS, antenna current 38 mA, REF_LOSS cleared
Parts used: NW-SA-GPS GPS surge arrestor (site reference) x1

Notes:
- 2025-06-10: Arrived on site. SNMP community: nwrs-mon was still the default, changed it during the visit. - Amara Pryce
- 2025-06-10: Customer informed. No further action needed.
```

The notes still hold a secret (the SNMP community) and a technician's name. Lesson 2.2 removes them.

### Reading a big table: keyset pagination

`OFFSET` paging (`LIMIT 100 OFFSET 1000000`) makes the database walk past a million rows to find page 10,001. It gets slower with every page. **Keyset pagination** remembers the last id you saw and asks for the next ones: `WHERE work_order_id > ? ORDER BY work_order_id LIMIT ?`. The primary key index jumps straight there, so every batch costs the same.

### Handing on one batch at a time: generators

A **generator** is a function that uses `yield` instead of `return`. Calling it runs nothing. Each time the caller asks for the next item, the function runs until the next `yield`, hands over a value, and pauses. So only one batch is in memory at a time. Our `build.py` chains generators: batches of rows, then one document at a time.

> **Coming from C#:** A generator is a method that returns `IEnumerable<T>` and uses `yield return`. It's lazy in the same way: nothing runs until someone iterates. Keyset paging is the same `Where(x => x.Id > lastId).OrderBy(x => x.Id).Take(100)` you'd write with EF Core.
> **Where it breaks:** A Python generator can be iterated **once**. A second `for` loop over the same generator object gets nothing, with no error. Call the function again to start over. Also, `sqlite3.Row` is not an entity: it's a read-only row you index by column name, like `row["ticket_ref"]`.

## See it

Seven work orders, read three at a time with keyset pagination and a generator:

```python
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("CREATE TABLE work_orders (work_order_id INTEGER PRIMARY KEY, ticket_ref TEXT)")
conn.executemany("INSERT INTO work_orders VALUES (?, ?)", [(i, f"SR-{i:06d}") for i in range(1001, 1008)])
QUERY = "SELECT * FROM work_orders WHERE work_order_id > ? ORDER BY work_order_id LIMIT ?"

def batches(size: int):
    last_id = 0
    while rows := conn.execute(QUERY, (last_id, size)).fetchall():
        yield rows                    # pause here until the caller asks for more
        last_id = rows[-1][0]

for batch in batches(3):
    print([ref for _, ref in batch])
```

```text
['SR-001001', 'SR-001002', 'SR-001003']
['SR-001004', 'SR-001005', 'SR-001006']
['SR-001007']
```

`rows := ...` is an **assignment expression** (people call `:=` "the walrus"). It assigns and tests in one step: the loop stops when `fetchall()` returns an empty list. In C# you'd write `while ((rows = Fetch()).Count > 0)`. In the lab you can use a plain `while True:` with `if not rows: return` instead; both are fine.

## Try it

1. Copy the "See it" code into `scratch.py` in your `start/` folder and run it with `uv run python scratch.py`.
2. Add `gen = batches(3)` and `print(gen)` before the loop. You get `<generator object batches at 0x...>`: nothing has queried the database yet. Then call `next(gen)` twice and see the first two batches.
3. Loop over the same `gen` twice. The second loop prints nothing. That's the "iterate once" rule.

## Watch out

- **Using `OFFSET`.** It works on 300 rows and crawls on 30 million. Use `WHERE id > last_id`. The Lab 2.1 test checks the SQL you send.
- **Yielding an empty batch at the end.** Check for "no rows" *before* you `yield`, or the caller gets `[]` as a last batch.
- **Forgetting to move `last_id`.** The loop then reads the first batch forever. Set it from the last row: `rows[-1]["work_order_id"]`. In the lab, rows are `sqlite3.Row` objects (`open_legacy_db` sets `row_factory`), so you read a column by name, like a `DataRow` in ADO.NET. A plain tuple row would need `rows[-1][0]`.
- **"Just one more column".** Every extra column is more noise and more data to protect. If a column doesn't help a technician fix a radio, leave it in the database.

## Recap

- Flatten each work order, with its notes and parts, into one Markdown document.
- Read only an allowlist of columns, and keep only lean metadata for filters and citations.
- Keyset pagination (`id > last_id`) costs the same for every batch. `OFFSET` gets slower.
- Generators (`yield`) keep one batch in memory at a time, like `yield return` in C#.

**Next:** [Lesson 2.2: Redaction](02-redaction.md), then [Lab 2.1: Flatten and sanitize](../labs/lab-2-1-flatten-sanitize/README.md)
