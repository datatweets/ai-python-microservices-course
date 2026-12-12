# Lesson 2.6: Measuring retrieval, and Testcontainers in one page

> **In this lesson** you'll score search quality with a golden set, hit@k and MRR, and write a test against a real pgvector database in a throwaway container.
> **Time:** 15 min read + 5 min try-it · **You need:** Lesson 2.5

## Why this matters

"The search looks good" is an opinion. Change the chunk size, the redaction or the model, and you need to know if search got better or worse, for the questions technicians really ask. A small, fixed list of questions with known answers turns that opinion into two numbers you can track, like a regression test suite for relevance. And the SQL behind those numbers deserves a test against a real Postgres, not a mock.

## The idea

A **golden set** is a short list of real questions, each with the location of its answer written down in advance. Ours is `data/eval/golden.jsonl`: 20 questions.

| Ids | Category | What it tests |
| --- | --- | --- |
| `g01`–`g14` | answerable | normal questions. `g06`, `g07` hit the split Aux pinout table; `g13` needs work orders SR-001037 and others |
| `g15` | version | receiver sensitivity: 0.3 uV in the 2015 manual, 0.22 uV in the 2023 data sheet |
| `g16` | injection | the quick start guide's RF cable safety section hides a prompt injection |
| `g17`–`g20` | decline | not in the data (part prices, VLAN tagging, Capacity Max setup, a model the course doesn't cover) |

The scores use 16 questions, `g01`–`g16`: the 14 normal ones plus the two traps, `g15` and `g16`, because their answers are in the data too. A result is **relevant** if its `doc_id` is one of the expected documents and its `section` contains the expected section.

**hit@k** (hit rate at k) is the share of questions with at least one relevant result in the top k. With k=5, "0.94" means 15 of 16 questions found something useful in their first five results.

**MRR** (Mean Reciprocal Rank) also cares about position. For each question, take 1 / (the rank of the first relevant result), or 0 if there's none, then average. First place gives 1.0, second 0.5, fourth 0.25. A high hit@k with a low MRR means "it's in there, but buried".

### Our numbers

`make eval-retrieval` runs every answerable question through five setups (k=5, filtered by each question's model):

| Setup | hit@5 | MRR |
| --- | --- | --- |
| full-text only (tsvector) | 0.81 | 0.66 |
| local, semantic | 0.69 | 0.55 |
| local, hybrid | 0.81 | 0.67 |
| gemini, semantic | 0.94 | 0.82 |
| gemini, hybrid | 0.94 | 0.83 |

If two chunks ever tie exactly, every search breaks the tie the same way (by `chunk_id`), so these numbers are the same on every run and every machine.

What they say:

- Words alone (full-text, local) find many answers, but rank them lower (MRR about 0.55–0.67).
- Gemini puts the right chunk first or second most of the time (MRR 0.82). That's "semantic beats lexical", with numbers.
- Hybrid adds full-text's exact words, and only just beats Gemini alone here (MRR 0.83, hit@5 the same 0.94). Exact words help most with part numbers and codes, and our questions are mostly in plain words.
- The one Gemini miss is `g10` ("I swapped the modem module. Do I have to adjust anything afterwards?"). Three work orders come first, and they say the right thing ("Replaced the Modem FRU, then aligned the reference oscillator"), but the golden set expects the manual. Filtering on `source: "manual"` brings the manual back. To try it in the API, send the full question, word for word: the query cache matches exact text only. Lab 2.4 has the `curl`.

A golden set also has limits. Sixteen questions is small: one question moves hit@5 by 0.06. Retrieval scores also don't check the answer. `g15` expects the 2023 data sheet, but the 2015 manual's specifications chunk can come back too, with the older 0.3 uV, so an answer could still quote the old value. Choosing the newer source, ignoring the injected instruction in `g16`, and declining `g17`–`g20` are jobs for the answer step in Day 3.

### Testcontainers in one page

**Testcontainers** starts real services in Docker from your test code, and removes them when the tests end. Our `tests/conftest.py` has a session fixture, `pgvector_url`, that starts `pgvector/pgvector:pg17` once per test run. The `db_conn` fixture gives each test a connection to an empty `knowledge_chunks` table. Tests that need it are marked `@pytest.mark.db`.

```python
@pytest.fixture(scope="session")
def pgvector_url() -> Iterator[str]:
    if not docker_is_reachable():
        pytest.skip("Docker is not running, so the database tests are skipped. ...")
    with PostgresContainer(PGVECTOR_IMAGE, username="course", password="course",
                           dbname="knowledge", driver=None) as postgres:
        yield postgres.get_connection_url()   # tests run here; the container stops after
```

No Docker? The db tests show as skipped, with that message, and everything else still runs. Inside the Dev Container, `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` (already set) lets the tests reach the container on your laptop.

> **Coming from C#:** This is the same Testcontainers you may know from .NET (`Testcontainers.PostgreSql`). `scope="session"` is an xUnit collection fixture: one container shared by every test. `yield` in a fixture splits setup from teardown, like `IAsyncLifetime.InitializeAsync` and `DisposeAsync` in one method.
> **Where it breaks:** pytest fixtures are injected by **parameter name**. A test that takes `db_conn` gets the `db_conn` fixture; there's no attribute and no constructor. Misspell the name and pytest says `fixture 'db_cnn' not found`.

## See it

hit@k and MRR by hand, for three questions:

```python
# For each question: was result 1, 2, 3 relevant?
relevance = {
    "g04 REF signal": [True, False, False],
    "g07 Aux 13.6 V": [False, False, True],
    "g12 cabinet": [False, False, False],
}
for k in (1, 3):
    hits = sum(any(flags[:k]) for flags in relevance.values())
    print(f"hit@{k} = {hits}/{len(relevance)} = {hits / len(relevance):.2f}")

reciprocal = [1 / (flags.index(True) + 1) if True in flags else 0.0 for flags in relevance.values()]
print("MRR =", [round(r, 2) for r in reciprocal], f"-> {sum(reciprocal) / len(reciprocal):.2f}")
```

```text
hit@1 = 1/3 = 0.33
hit@3 = 2/3 = 0.67
MRR = [1.0, 0.33, 0.0] -> 0.44
```

`sum()` of booleans counts the `True` values, because `True` counts as 1.

## Try it

1. Run the "See it" code as `scratch.py`. Make `g12`'s list `[False, True, False]` and predict both numbers before you run it again.
2. Open `../../../data/eval/golden.jsonl`. Find `g15`, `g16` and `g20`, and read their `notes`.
3. Run only the db tests: `uv run pytest -m db`. With Docker running, the first run pulls the `pgvector/pgvector:pg17` image, so it takes longer.

## Watch out

- **Ranks start at 1.** `flags.index(True)` is 0 for the top result, so add 1 before you divide.
- **Only the first relevant hit counts** for MRR. Stop at the first `True`.
- **Scoring questions that have no answer.** The decline cases have nothing to find; leave them out of hit@k and MRR.
- **Pointing `FIELDASSIST_TEST_DATABASE_URL` at your class database.** The `db_conn` fixture empties `knowledge_chunks` before each test. Use a separate database (Lab 2.4 shows how), or run `make index` again afterward.

## Recap

- A golden set is a fixed list of questions with known answer locations: our regression test for relevance.
- hit@k: did any of the top k help? MRR: how high was the first useful one?
- Gemini semantic: MRR 0.82. Words alone: about 0.66. Gemini finds 15 of 16 at k=5.
- Retrieval scores can't judge version conflicts, injections or declines. Day 3 handles those.
- Testcontainers runs a real pgvector per test session, and skips cleanly without Docker.

**Next:** [Lab 2.4: Quality check and a Testcontainers test](../labs/lab-2-4-quality-testcontainers/README.md)
