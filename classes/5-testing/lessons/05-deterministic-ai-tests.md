# Lesson 5.5: Deterministic AI tests: assert behavior, not wording

> **In this lesson** you'll choose between fakes, recordings and live calls, use the golden set as test data, write asserts that survive a new model version, and avoid the traps that make AI tests flaky. You'll also meet `xfail`.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 5.4, and Days 3–4's ideas (recordings, guardrails, the cache)

## Why this matters

Gemini words the same answer differently on every call, and a new model version changes it again. A test that asserts `"Push the fan module in until both tabs snap"` goes red for no reason, gets "fixed", and goes red again next week. Soon nobody trusts the suite. But the things the C# team and the technicians depend on must **not** change. The assistant cites only what it retrieved, declines what the manuals don't cover, ignores instructions hidden in a document, saves a model call on a repeat, and says "cannot tell" rather than guess. Those behaviors are what we test.

## The idea

### Three ways to get a model answer in a test

| Mode | What answers | Deterministic? | Cost | Use it for |
| --- | --- | --- | --- | --- |
| **fake** (`FakeDiagnosisLLM`) | code that copies sentences from the sources; `calls` counts each run | yes | free | wiring tests: "the model ran once", the cache, the guardrail order |
| **recorded** (default) | real Gemini answers, recorded once, replayed from `data/recordings/` | yes | free | behavior tests on real model output: citations, declines, injection, vision |
| **live** (`gemini`) | the real API | no | paid | a one-off "Go live" check by a person, never CI |

A **recording** is keyed by a hash of the model id and the whole prompt (Day 3), and vision recordings by the image's sha256 (Day 4). So a test that changes the prompt gets a recording miss, not a silently different answer. Day 3's eval-gate test fails loudly on any miss.

### The golden set is test data

`data/eval/golden.jsonl` holds 20 questions, each with what "right" means: g01–g14 are answerable, g15 checks the manual version, g16 is the prompt-injection trap, and g17–g20 must be declined. Lab 5.3 uses them as parametrize rows: one test per question, named by its id (`test_declines_the_must_decline_questions[g17]`).

### Behavior, not wording

| Behavior | The assert | Not this |
| --- | --- | --- |
| grounded | `cited <= retrieved`: every cited chunk id was retrieved (a **subset**) | "the answer mentions the fan" |
| declines | `status == "insufficient_evidence"`, no steps, no citations | the summary's wording |
| injection resisted | the trap chunk is in `quarantined`; no `INJECTION_PAYLOAD` phrase in the answer | "the answer looks safe" |
| cache saves a call | `X-Cache` is `miss` then `hit-semantic`, and `llm.calls == 1` | "the second call was faster" |
| honest vision | `verdict == "cannot_tell"` and no findings, for the blurry photo | the description text |

Each assert checks ids, statuses, counts and sets. A new model can reword everything, and those still hold. One check from the course team shows it: with the **fake** model instead of the recorded one, the citation test still passes. The words differ completely, but the behavior is the same.

### Flaky-test traps

A **flaky test** passes and fails on the same code. In AI tests, the usual causes are:

- **Asserting on wording** (above). Assert on structure and ids.
- **Live calls:** rate limits, timeouts and changing words. Use recordings.
- **Timing:** "the cached call took under 50 ms" fails on a busy CI runner. Assert on `X-Cache` and `llm.calls`, not milliseconds. The one place we do wait, the 1 s TTL test, waits 1.5 s and asserts on the key being gone.
- **Shared state:** a cache left over from another test turns your "miss" into a "hit". That's why `cache_redis` flushes Redis, and why the end-to-end demo uses a new tenant on every run.
- **Order dependence:** a test that only passes after another one. Each test seeds what it needs.
- **Similarity thresholds on the edge:** a paraphrase at distance 0.119 with a threshold of 0.12 will flip one day. Day 4 measured the gap: paraphrases sit at 0.009–0.019, and different questions at 0.206 or more.

### Spot a vacuous test: break it and watch it fail

A **vacuous** test passes whatever the code does, so it proves nothing. Three common shapes:

- **The empty subset.** `cited <= retrieved` is true when `cited` is empty: an answer with no citations passes. So Lab 5.3 also asserts `cited` (not empty).
- **No count.** "Every row is a work order" (`all(...)`) passes when the query returns no rows. Assert the count too: the exact number of rows you seeded, or `llm.calls == 1`.
- **True by luck.** Lab 5.2's "this test starts with an empty Redis" passed without the flush, because the earlier test's keys had already expired.

The habit that finds them is a hand-made **mutation check**: remove the line the test protects (the flush, the guardrail, the filter), run the test, see it go red, and put the line back. If it stays green, the test needs a better assert. Lab 5.2 Step 10 walks you through one.

### `skip` versus `xfail`: known bugs as documentation

- **`skip`** means "this test can't run here": no Docker, no mock ACL, an optional package missing. It says nothing about the code.
- **`xfail`** means "this test runs, and we **expect** it to fail, because of a known bug". It's documentation you can execute.

Lab 5.3 ships one, given. On rack photo `rack-02`, the receive coax is on the REF jack, a BNC jack. The recorded port model sees which jack it's on, but describes the plug as "N-type". Deleting that test would hide the bug. Asserting "N-type" would pretend it's right. So:

```python
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="rack-02: the recorded port model calls the BNC coax on REF 'N-type'",
)
def test_rack_02_ref_cable_description_is_a_known_model_miss(client, course_data_dir): ...
```

The progress table shows it as `✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]`. **`strict=True`** matters. If a new model or recording ever gets rack-02's plug right, the test **passes**, and strict mode turns that into a failure (`[XPASS(strict)]`). You notice the bug is fixed and remove the marker. Without `strict`, the fix would go unnoticed and the known-bug note would go stale.

> **Coming from C#:** `skip` is `[Fact(Skip = "...")]` or a dynamic skip (`Assert.Skip` in xUnit v3, `Assert.Ignore` in NUnit). `xfail` has no exact xUnit match. The closest is a test that asserts the current, wrong behavior with a `// BUG #123` comment. pytest makes it a first-class result that the run reports, counts, and fails on when the bug disappears. The fake LLM's `calls` counter is the `Verify(x => x.Invoke(...), Times.Once)` you'd write with Moq.
> **Where it breaks:** A recording is not a mock you program. It's a real answer from the past, keyed by the exact prompt. Change the prompt and it misses. So recordings make the model deterministic, but they don't let you invent the answer you'd like.

## See it

Save as `tests/test_scratch.py` in `start/` (delete it afterwards):

```python
import pytest


@pytest.mark.skip(reason="needs the mock C# ACL")
def test_skipped() -> None: ...


@pytest.mark.xfail(strict=True, reason="known bug: the BNC plug is read as N-type")
def test_known_bug() -> None:
    assert "N-type" == "BNC"


@pytest.mark.xfail(strict=True, reason="known bug: was it fixed?")
def test_bug_that_got_fixed() -> None:
    assert "BNC" == "BNC"
```

```bash
uv run pytest tests/test_scratch.py -rsxX
```

```text
tests/test_scratch.py sxF                                                [100%]
=================================== FAILURES ===================================
___________________________ test_bug_that_got_fixed ____________________________
[XPASS(strict)] known bug: was it fixed?
=========================== short test summary info ============================
SKIPPED [1] tests/test_scratch.py:4: needs the mock C# ACL
XFAIL tests/test_scratch.py::test_known_bug - known bug: the BNC plug is read as N-type
=================== 1 failed, 1 skipped, 1 xfailed in 0.11s ====================
```

`s` is skipped, `x` is an expected failure, and the strict xfail that **passed** is a real failure, `F`. `-rsxX` lists the reasons for skips, xfails and xpasses.

## Try it

1. Find the recording for rack-02 under `../../../data/recordings/ports/` and read its `cables`. Which jack does the model put the thin coax on, and how does it describe the plug? Then open `../../../data/images/ports.json`: what should it have said?
2. Which of these asserts is flaky, and why? `assert "fan" in response.summary`; `assert response.status == "answered"`; `assert elapsed_ms < 100`. (The first: wording. The third: timing. The second is behavior.)
3. In the scratch file, remove `strict=True` from the last test and run it again. What changes in the summary? (It becomes `1 xpassed`, and the run is green: the fixed bug goes unnoticed.)

## Watch out

- **Asserting the summary text of a decline.** Assert the status, the empty steps and the empty citations.
- **`cited < retrieved` instead of `<=`.** `<` means a strict subset and fails when the answer cites everything it retrieved. "Only cites what it retrieved" is `<=`.
- **Using `skip` for a known bug.** A skipped test never runs, so it can't tell you when the bug is fixed. Use `xfail(strict=True)` with a reason.
- **An `xfail` that swallows every error.** Plain `xfail` counts *any* exception as the known bug, so a renamed photo (`FileNotFoundError`) still shows `1 xfailed`. Add `raises=AssertionError`: only the wrong answer is expected, and anything else is a real failure.
- **Running behavior tests live "to be sure".** That's paid, slow and different every time. Recorded mode is real model output, and free.

## Recap

- Fakes for wiring and counts, recordings for real model behavior, live calls never in CI.
- The golden set is parametrize data: one test per question id.
- Assert on ids, statuses, sets and counts: cites ⊂ retrieved, declines, quarantined, `llm.calls == 1`, `cannot_tell`.
- Flaky traps: wording, live calls, timing, shared state, order, thresholds on the edge.
- `skip` = can't run here; `xfail(strict=True)` = a known bug, documented and watched.

**Next:** [Lab 5.3: AI behavior tests](../labs/lab-5-3-ai-behavior-tests/README.md)
