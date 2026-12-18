# Lesson 2.2: Redaction: secrets and personal data

> **In this lesson** you'll remove secrets and personal data from free text before it's embedded, count what you removed, and prove it with tests.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 2.1, basic regular expressions

## Why this matters

Technicians write notes like "Called Dana Whitfield on (212) 555-0142" and "password: Nw!site2024". Once that text is in the vector index, any search, or any answer an LLM writes in Day 3, can show it to someone who shouldn't see it. A vector index is also hard to audit and hard to delete from. So we clean the text **before** anything is embedded.

## The idea

**Redaction** means replacing sensitive text with a placeholder, like `[EMAIL]` or `[SECRET]`. **PII** (personally identifiable information) is data that points to a person: names, phone numbers, email addresses, home or street addresses.

We use two defenses, one after the other:

1. **Allowlist** (Lesson 2.1): read only the columns we need. Whole columns of personal data, like `customer_contact` and the `technicians` table, never leave the database. This is the strong defense: you can't leak what you never read.
2. **Denylist** (this lesson): free text, like notes and log lines, can't be allowlisted. So we search it for known patterns and replace them.

Our denylist runs in this order, because the order matters:

| Order | Tag | Example in | Example out |
| --- | --- | --- | --- |
| 1 | `SECRET` (labeled) | `password: Nw!site2024` | `password: [SECRET]` |
| 2 | `SECRET` (bare key) | `fdx_live_0123456789abcdef0123` | `[SECRET]` |
| 3 | `EMAIL` | `dana.whitfield@northwind-fs.example` | `[EMAIL]` |
| 4 | `IP` | `10.44.12.7` (but not firmware `R02.07.00`) | `[IP]` |
| 5 | `PHONE` | `(212) 555-0142`, `212-555-0142`, `+1 415 555 0117` | `[PHONE]` |
| 6 | `ADDRESS` | `1450 Quarry Road` | `[ADDRESS]` |
| 7 | `NAME` | `Dana Whitfield` (from the technician list) | `[NAME]` |

Each rule only sees what the rules before it left behind. Emails go before IPs: in `ops@10.20.30.40` the email rule must see the whole address, or the IP rule leaves `ops@[IP]` and the name leaks. Secrets go first, so a password is removed whole and counted once, as a secret, not also as an IP or an email. Secrets also keep their label (`password: [SECRET]`), so the note still reads well. Names come last and use a lookup list, because no pattern can tell a name from other capitalized words.

`pattern.subn(replacement, text)` replaces every match and also returns how many it replaced. We add those numbers up per tag and print them on every `make index` run. If a run suddenly redacts zero phone numbers, something changed.

> **Coming from C#:** Python's `re` module is `System.Text.RegularExpressions`. `re.compile(pattern)` is `new Regex(pattern)`, `pattern.subn(...)` is `Regex.Replace` plus a match count, and `(?P<key>...)` with `\g<key>` is a named group, like `(?<key>...)` with `${key}`.
> **Where it breaks:** Python names a group with `(?P<name>...)` (note the `P`), and refers to it in a replacement as `\g<name>`, not `${name}`. Use raw strings, `r"..."`, so `\b` stays a word boundary instead of becoming a backspace.

## See it

Two rules, applied in order, with counts:

```python
import re

PASSWORD = re.compile(r"(?i)\b(?P<key>password|pwd)\s*[:=]\s*\S+")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")

note = "Gate code changed. Password: Nw!site2024 - ask dana.whitfield@northwind-fs.example"
note, secrets = PASSWORD.subn(r"\g<key>: [SECRET]", note)
note, emails = EMAIL.subn("[EMAIL]", note)
print(note)
print({"SECRET": secrets, "EMAIL": emails})
```

```text
Gate code changed. Password: [SECRET] - ask [EMAIL]
{'SECRET': 1, 'EMAIL': 1}
```

`(?i)` makes the pattern ignore case, so `Password:` matches too. The label keeps its original spelling because the replacement reuses the `key` group.

## Prove it with tests

A redaction rule you haven't tested is a hope, not a control. Lab 2.1 has three kinds of test:

- **Unit tests** with small, known inputs: `"Call me on (212) 555-0142 please."` must become `"Call me on [PHONE] please."`.
- **A sweep over the real data:** `test_real_legacy_database_has_no_leaks_after_redaction` flattens and redacts all 300 work orders, then searches every document for anything that still looks like an email, phone, IP, secret or technician name.
- **Exact replacement texts:** the shipped vectors were made from the reference text, so `test_redact_writes_the_exact_replacement_texts` pins each one (`token: abc` → `token=[SECRET]`), and `test_your_work_orders_match_the_shipped_chunks` compares all 300 redacted work orders with the shipped chunks.

The sweep is the one that catches the surprises: a phone format you didn't think of, or a name in capitals.

## Try it

1. Copy the "See it" code into `scratch.py` in `start/` and run it with `uv run python scratch.py`.
2. Change the note to `"pwd=abc123 and PASSWORD: x"`. Both secrets are replaced, so the count is 2. The first label comes back as `pwd: [SECRET]`: the replacement always writes `: `.
3. Add an IP rule: `re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")`. Check that `"login from 10.44.12.7, firmware R02.07.00"` keeps the firmware version. This short pattern is simpler than the lab's (which also rejects parts above 255, such as `999.1.1.1`), but on our data both give identical chunks: the notes and logs have no such numbers. The lab uses the stricter one, as the TODO gives it.

## Watch out

- **A pattern that is too greedy.** `\d+(\.\d+)+` matches the `02.07.00` in firmware `R02.07.00` as an IP. An IPv4 address has exactly four parts.
- **Case-sensitive names.** Notes say `DANA WHITFIELD` too. Compile the name pattern with `re.IGNORECASE`.
- **Counts with zeros.** Store a tag only when `subn` found something, so "nothing found" gives `{}`.
- **Redacting after embedding.** Too late: the vector was made from the raw text. Redact first, then chunk, then embed.

## Recap

- Redact before you embed: the index is a copy that's hard to audit and hard to delete from.
- Allowlist columns first (strong), then a denylist of patterns over free text.
- Order matters: secrets, emails, IPs, phones, addresses, then names from a lookup list.
- Count what you redact, and test it with known cases plus a sweep over the real data.

**Next:** [Lab 2.1: Flatten and sanitize](../labs/lab-2-1-flatten-sanitize/README.md)
