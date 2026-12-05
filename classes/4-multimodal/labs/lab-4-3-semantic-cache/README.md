# Lab 4.3: A cache in front of `/diagnose`

**Goal:** build a Redis semantic cache (exact key, KNN lookup, store with TTL, invalidation) and see a paraphrased question skip the model · **Time:** 65 min · **Files you'll edit:** `app/services/cache.py`

## What you'll build

The same `POST /api/v1/diagnose` as Class 3, with a cache in front. Ask a golden question, then a paraphrase, then the question again:

```bash
make demo-cache
```

```text
Tenant demo-be29cc97
  Q: The cooling fan on the amplifier stopped and the front panel shows a blinking red fan light. What should I check first?
     X-Cache: miss             72.3 ms   tokens 1550+282   cached=False   provider=recorded
     The blinking red fan light and stopped fan are likely caused by a loose fan connector J7 or J8 after transport
  Q: My amplifier's cooling fan has stopped and the front panel fan light is blinking red. What do I check first?
     X-Cache: hit-semantic     18.8 ms   tokens 0+0   cached=True   provider=recorded
     X-Cache-Distance: 0.0188   X-Cache-Saved-Tokens: 1832
     The blinking red fan light and stopped fan are likely caused by a loose fan connector J7 or J8 after transport
  Q: The cooling fan on the amplifier stopped and the front panel shows a blinking red fan light. What should I check first?
     X-Cache: hit-exact        15.7 ms   tokens 0+0   cached=True   provider=recorded
```

The second and third requests never reach the model: 1,832 tokens saved each.

## Before you start

- [ ] You've read [Lesson 4.4](../../lessons/04-semantic-cache.md).
- [ ] You're in `classes/4-multimodal/start`. Search for `TODO(lab4.3)`: there are five markers, all in `app/services/cache.py`.
- [ ] **Docker is running.** Eight of the thirteen tests use a real Redis 8 in a throwaway container (Testcontainers, `redis:8.2`). Without Docker they're skipped, not failed.
- [ ] For Steps 5 and 6: `make db-up`, `make index` and `make redis-up` (Redis 8 on `localhost:6379`). Inside the Dev Container, `FIELDASSIST_REDIS_URL` is already set to `redis://host.docker.internal:6379/0`. Port 6379 taken? See [SETUP.md](../../../../SETUP.md#class-4-redis-the-answer-cache). `bash scripts/check-setup.sh 4` (from the repo root) says if an older Redis already holds the port.
- [ ] Already given, so read them: `normalize_question`, `symptoms_key`, `escape_tag`, `vector_bytes`, `space_of`, `ensure_index`, `CacheHit`, `CacheOutcome`, `is_cacheable`, `cached_response`, `SemanticCache.prefilter`, `DiagnosisCache` (it makes every cache call safe), `get_tenant` and `cache_check` (the cache's line in `/health/ready`), all in `app/services/cache.py`; `set_cache_headers` and `diagnose` in `app/api/diagnose.py`.

Run `make lab N=3` now: `✘ Lab 4.3   0/13 passing   (13 to go)`. The list shows four TODOs, not five: the invalidation test first stores entries, so it stops at `store` until Step 3 is done.

Until this lab is finished, `/diagnose` works as in Class 3 and says `X-Cache: bypass`. The log line says why: `cache-skipped: TODO(lab4.3): Wire the cache around compute() (which runs the RAG chain).`

## Steps

### Step 1: The exact-match key

Find `# TODO(lab4.3): Build the exact-match key.` Make a fingerprint of the question from three parts, joined by `"\n"`: the model's value, the normalized question (`normalize_question`) and the symptoms (`symptoms_key`). Hash it with sha256, and return the key in the exact format the TODO shows: prefix, version, tenant, digest.

<details><summary>Hint</summary>

`"\n".join([a, b, c])` is `string.Join("\n", a, b, c)`. `hashlib.sha256(text.encode()).hexdigest()` gives 64 hex characters; `.encode()` turns the `str` into UTF-8 bytes first. `req.model` is an enum: `.value` is its text, `"RX-200"`.
</details>

<details><summary>Show the answer</summary>

```python
    fingerprint = "\n".join(
        [req.model.value, normalize_question(req.question), symptoms_key(req.symptoms)]
    )
    digest = hashlib.sha256(fingerprint.encode()).hexdigest()
    return f"{KEY_PREFIX}:v{source_version}:{tenant}:{digest}"
```
</details>

**Predict, then run.** Two RX-200 requests: `"Fan alarm after the update?"` and `"  fan ALARM after   the update? "`. Same key for tenant `acme`? And the first question for `acme` vs `globex`? Guess, then try it in `uv run python` with `exact_key(DiagnosisRequest(model="RX-200", question=...), "acme", 1)` (`from app.services.cache import exact_key` and `from app.models.diagnosis import DiagnosisRequest`).

<details><summary>Answer</summary>

The two questions share one key: `normalize_question` lowercases and squeezes the spaces before the hash, so the second ask is a `hit-exact`. `acme` and `globex` get different keys, `fielddx:cache:v1:acme:80afb94d…` and `fielddx:cache:v1:globex:80afb94d…`: the same digest, but the tenant is part of the key, so tenants never share answers.
</details>

Check:

```bash
uv run pytest -m lab4_3 -k exact_key
```

```text
3 passed, 1 skipped, 205 deselected
```

Then run the "See it" code of [Lesson 4.4](../../lessons/04-semantic-cache.md#see-it).

### Step 2: Wire the cache around the chain

Find `# TODO(lab4.3): Wire the cache around compute() (which runs the RAG chain).` It's the whole policy in six lines:

1. Ask `cache.lookup`. A hit? Return a `CacheOutcome` of `cached_response(hit)` with the hit's kind, distance and saved tokens. `cached_response` (given) sets a new `answerId`, zero tokens and `usage.cached = true`.
2. A miss: `compute()` the answer. Store it only if `is_cacheable` says so (a decline is never cached).
3. Return a `CacheOutcome` of the response with `cache.miss_status`: `"miss"`, or `"bypass"` when the cache is off.

`cache` is the given `DiagnosisCache`, not Redis itself: it embeds the question once, and turns any Redis problem into a bypass, so a cache failure never fails a request.

<details><summary>Show the answer</summary>

```python
    hit = cache.lookup(request)
    if hit is not None:
        return CacheOutcome(cached_response(hit), hit.kind, hit.distance, hit.saved_tokens)
    response = compute()
    if is_cacheable(response):
        cache.store(request, response)
    return CacheOutcome(response, cache.miss_status)
```
</details>

Check (these use a stub cache, no Redis):

```bash
uv run pytest -m lab4_3 -k answer_with_cache
```

```text
2 passed, 1 skipped, 206 deselected
```

### Step 3: Look up and store in Redis

Two TODOs in `SemanticCache`. Do `store` first (it's simpler), then `lookup`.

**`store`**, at `# TODO(lab4.3): Write both keys in one pipeline, each with the TTL.` Write the response JSON under the exact key with `ex=self.ttl_seconds`, and a hash under `f"{key}:vec"` with the fields the TODO lists. Then `expire` the hash. A Redis **pipeline** sends all commands in one round trip.

**`lookup`**, at `# TODO(lab4.3): Look up the exact key first, then do a KNN 1 vector search.`

1. A response JSON under the exact key? Parse it (`DiagnosisResponse.model_validate_json`) and return a `"hit-exact"` `CacheHit`.
2. Otherwise a KNN 1 search inside `self.prefilter(req, embedding)`, with the query vector as raw float32 bytes (`vector_bytes`). The TODO gives the exact `Query(...)`.
3. No document, or `float(doc.distance) > self.threshold`: return `None`. Otherwise return a `"hit-semantic"` `CacheHit` with the distance.

<details><summary>Hint</summary>

`with self.client.pipeline() as pipe:` queues commands; nothing reaches Redis until `pipe.execute()`. Hash fields must be strings, numbers or bytes: `str(self.source_version)`, and `vector_bytes(embedding.vector)` for the embedding. In the search result, `result.docs` is a list, and each doc has the fields you asked for as attributes: `doc.distance` (a string, so `float(...)`) and `doc.response`.
</details>

<details><summary>Show the answer</summary>

`lookup`:

```python
        raw = self.client.get(exact_key(req, self.tenant, self.source_version))
        if raw:
            return CacheHit("hit-exact", DiagnosisResponse.model_validate_json(raw))
        query = (
            Query(f"{self.prefilter(req, embedding)}=>[KNN 1 @embedding $vec AS distance]")
            .return_fields("response", "distance")
            .dialect(2)
        )
        result = self.client.ft(INDEX_NAME).search(
            query, query_params={"vec": vector_bytes(embedding.vector)}
        )
        if not result.docs:
            return None
        doc = result.docs[0]
        distance = float(doc.distance)
        if distance > self.threshold:
            return None
        return CacheHit(
            "hit-semantic", DiagnosisResponse.model_validate_json(doc.response), distance
        )
```

`store`:

```python
        key = exact_key(req, self.tenant, self.source_version)
        payload = response.model_dump_json()
        with self.client.pipeline() as pipe:
            pipe.set(key, payload, ex=self.ttl_seconds)
            pipe.hset(
                f"{key}:vec",
                mapping={
                    "tenant": self.tenant,
                    "version": str(self.source_version),
                    "model": req.model.value,
                    "symptoms": symptoms_key(req.symptoms),
                    "space": space_of(embedding),
                    "embedding": vector_bytes(embedding.vector),
                    "question": req.question,
                    "response": payload,
                },
            )
            pipe.expire(f"{key}:vec", self.ttl_seconds)
            pipe.execute()
```
</details>

Check (real Redis, so Docker must be running):

```bash
uv run pytest -m lab4_3 -k "lookup or semantic_hit or expire"
```

```text
4 passed, 1 skipped, 204 deselected
```

These four prove an exact hit, a semantic hit at distance 0.034 and a miss at 0.234 (threshold 0.12), no hits across tenants, versions or models, and a TTL on both keys.

### Step 4: The whole endpoint, with a counting fake model

No new code. Three tests run `/diagnose` end to end against the real Redis, with `FakeDiagnosisLLM`, which counts its calls:

```bash
uv run pytest -m lab4_3 -k "skips_the_llm or tenants_do_not or reindexing"
```

```text
3 passed, 1 skipped, 205 deselected
```

- `test_a_paraphrased_repeat_question_skips_the_llm`: a question, then a paraphrase: `miss` then `hit-semantic`, and `llm.calls == 1`. That's the promise of the cache, as a test.
- `test_tenants_do_not_share_cached_answers`: `acme` and `globex` both miss; `acme` again hits; `X-Tenant-ID: acme:*` gets a 422.
- `test_reindexing_makes_old_answers_unreachable`: the index version moves from 1 to 2, and the same question misses again.

### Step 5: See it on the real stack

Start everything (the API in its own terminal), then run the demo:

```bash
make db-up && make index && make redis-up
make run
make demo-cache
```

You get the output from the top of this page. Each run uses a fresh tenant id, so the first request is always a miss. Moved Redis to another port? Set `FIELDASSIST_REDIS_URL` to match and restart `make run`: `fastapi dev` reloads only on `.py` changes, not on `.env`. Now look at the headers yourself:

```bash
curl -si localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -H 'X-Tenant-ID: acme' \
  -d '{"model": "RX-200", "question": "The cooling fan on the amplifier stopped and the front panel shows a blinking red fan light. What should I check first?"}' \
  | grep -iE 'x-cache|server-timing'
```

Run it twice:

```text
x-cache: miss
server-timing: app;dur=12.3
```

```text
x-cache: hit-exact
x-cache-saved-tokens: 1832
server-timing: app;dur=0.4
```

`Server-Timing` is the time inside the endpoint. A recorded miss takes about 12 ms (the chain, the database, a replayed answer); a hit about 0.4 ms (exact) or 0.9 ms (semantic). On live Gemini the miss would take about 1 s (not measured in class), and each hit saves about 1,832 tokens, about $0.00027 at the placeholder prices: $0.27 per thousand repeats. The body of a hit says `"usage": {"inputTokens": 0, "outputTokens": 0, "estCostUsd": 0.0, "cached": true}`.

Then try:

- `-H 'X-Tenant-ID: globex'`: a miss. Tenants never share answers.
- `-H 'X-Tenant-ID: acme corp!'`: a 422 with `"detail":"X-Tenant-ID must be 1 to 64 letters, digits, '-' or '_'."`.
- `make redis-cli`, then `KEYS fielddx:cache:*` and `TTL <one of the keys>`. (`KEYS` is fine in a dev shell; in code, always `SCAN`.) `FT.INFO fielddx-cache-idx` shows the index. Type `exit` to leave.
- `curl -s localhost:8000/health/ready` shows `"cache":"ok"` next to `acl` and `db`.
- `make redis-down` and ask again: `x-cache: bypass`, a normal answer, and the log says `Cache off (X-Cache: bypass): Redis not reachable (ConnectionError) at redis://localhost:6379/0; use make redis-up.` `/health/ready` now says `"cache":"fail: Redis not reachable (ConnectionError), use make redis-up"`, still with status 200: the cache is optional, so the service stays ready. `make redis-up` again: the cache comes back within 15 s (the log says `... works again; cache on`), **empty**. Our Redis keeps nothing on disk, so the next question is a `miss` again, even for `acme`.

**Voice uses the same cache.** With Lab 4.2 done, run `make demo-voice CLIPS="q01-fan-alarm q01-fan-alarm"`: the first says `cache miss`, the second `cache hit-exact` (each run uses a fresh tenant, `Tenant demo-…`, so the first is always a miss). Declines are never stored, so q06 (warranty) misses every time.

### Step 6: Invalidate after a re-index

Find `# TODO(lab4.3): Delete all keys of this version and count them.` Walk the keys that match `f"{KEY_PREFIX}:v{source_version}:*"` with `client.scan_iter`, delete each with `client.unlink`, which returns 1, and return the total.

**If your class is behind,** the trainer may show this step instead; paste the answer and run the check.

<details><summary>Hint</summary>

`scan_iter(match=..., count=500)` is a generator: a `for` loop over it fetches the keys in batches of about 500, without blocking Redis the way `KEYS` does. Add up what `unlink` returns.
</details>

<details><summary>Show the answer</summary>

```python
    deleted = 0
    for key in client.scan_iter(match=f"{KEY_PREFIX}:v{source_version}:*", count=500):
        deleted += client.unlink(key)
    return deleted
```
</details>

Check:

```bash
uv run pytest -m lab4_3 -k invalidate
```

```text
1 passed, 1 skipped, 207 deselected
```

Now on the real stack. `make index ARGS=--full` updates all 477 chunks, so the index version moves on:

```bash
make index ARGS=--full      # ... Index now holds 109 log, 68 manual, 300 work_order. Index version 2.
```

Ask a question you cached before: `x-cache: miss`. The old entries are still in Redis, but nothing can reach them. Clean them up:

```bash
make cache-invalidate
```

```text
Index version now: 2. Cached keys per version: {1: 20, 2: 2}
  version 1: deleted 20 keys
```

Your counts depend on how many answers you cached (each one is 2 keys). A plain `make index` with nothing changed keeps the version (`nothing changed, nothing to embed`), so your cache stays valid.

## Check your work

```bash
make lab N=3
```

```text
================ 13 passed, 1 skipped, 195 deselected in 0.54s =================
================================= Lab progress =================================
  ✔ Lab 4.3   13/13 passing
```

And the whole class:

```bash
make check     # 203 passed, 6 skipped
```

After the optional Lab 4.4 (`make webrtc-check` installs aiortc), the same command says `203 passed, 5 skipped, 6 deselected`: the WebRTC tests are collected and left out, not skipped. `uv sync` removes aiortc again.

## Stretch goals (if you finish early)

- **Your own paraphrases.** In `recorded` mode, a question you make up misses the query cache and the recordings, so the fake answers and nothing is cached. Restart with `FIELDASSIST_LLM_PROVIDER=fake make run` and send, with one tenant: "the amp cooling fan quit and the fan light blinks red, what do I check first" (miss), the same with `QUIT` and extra spaces (hit-exact), then "my amp cooling fan quit and its fan light blinks red, what should I check first" (hit-semantic at 0.0465, with local vectors). Why do local vectors only match such close wording?
- **The voice twin.** In the default tenant (no `X-Tenant-ID` header), ask the typed golden question g15 ("What torque should I use on the fan mounting screws when I replace the RX-200 PA fan?"), then `make demo-voice CLIPS=q04-fan-torque TENANT=default`. The voice answer is a `hit-semantic` at distance 0.117, just under the threshold. And with `TTS=1` you hear a tone: the hit returned g15's summary, which has no recorded speech. What does that tell you about caching spoken answers?
- Set `FIELDASSIST_CACHE_SEMANTIC_THRESHOLD=0.25` and restart. Which pair from the Lesson 4.4 table would now give a wrong answer?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Always `x-cache: bypass`; the log says `cache-skipped: TODO(lab4.3): ...` | A Lab 4.3 TODO is still open | Finish Steps 1–3 |
| Always `x-cache: bypass`; the log says `Cache off (X-Cache: bypass): Redis not reachable (ConnectionError) at redis://localhost:6379/0` | Redis isn't running, or the URL is wrong | `make redis-up`; check `FIELDASSIST_REDIS_URL`, then restart `make run` (it doesn't reload `.env`) |
| Always `bypass`; the log says `Cache off (X-Cache: bypass): Redis 7.2.5 lacks vector search ...`, and `/health/ready` says `"cache":"fail: Redis 7.2.5 lacks vector search, use make redis-up"`. `make demo-cache` prints the same line under its first answer (`! bypass: /health/ready says ...`), and `make cache-invalidate` stops with `✘ Redis 7.2.5 lacks vector search at redis://localhost:6379/0; ...` | That Redis is older than 8: it has no Query Engine (`FT.CREATE`), often a Homebrew install on 6379 | `brew services stop redis`, then `make redis-up`; or start ours on another port: `REDIS_PORT=6380` and `FIELDASSIST_REDIS_URL=redis://localhost:6380/0` in `.env`, then restart `make run` (see SETUP.md, Ports in use) |
| `AssertionError: Return cache.miss_status, not a hard-coded 'miss'` | `answer_with_cache` returns `"miss"` on a miss | `CacheOutcome(response, cache.miss_status)`: with the cache off or Redis down it's `"bypass"` |
| `AssertionError: KNN queries with $params need .dialect(2)` | The `Query(...)` has no `.dialect(2)` | Add `.dialect(2)` after `.return_fields(...)`: query parameters (`$vec`) need dialect 2 |
| `AssertionError: KEYS blocks a big Redis: walk the keys with scan_iter(match=...)` | `invalidate` uses `client.keys(...)` | `for key in client.scan_iter(match=..., count=500)` |
| `x-cache: miss` every time for your own question, with `recording-miss` in `warnings` | Fake fallbacks are never cached (`is_cacheable`) | Use the shipped questions, or `FIELDASSIST_LLM_PROVIDER=fake` (stretch goal) |
| `AssertionError: Use normalize_question(...): case and extra spaces are not a new question` | The raw question is in the key | `normalize_question(req.question)` |
| `AssertionError: Both keys need the TTL (got [120, -1])` | The `:vec` hash has no expiry | `pipe.expire(f"{key}:vec", self.ttl_seconds)` |
| `AssertionError: Check is_cacheable(response): never cache a decline` | `store` runs for every response | `if is_cacheable(response):` |
| `AssertionError: Search with KNN 1 inside self.prefilter(...) and return the doc within the threshold` | The comparison is the wrong way round, or no search runs | Return `None` only when `distance > self.threshold` |
| `AssertionError: Got miss then miss` in the endpoint test | No semantic hits: the lookup or the store is incomplete | Pass the Step 3 tests first |
| `AssertionError: Key and search filter must include the version` | The version is missing from the key or the hash's `version` field | Use `self.source_version` in both |
| 8 tests `SKIPPED` with `Docker is not running, so the Redis tests are skipped.` | Docker Desktop is closed | Start Docker, run again |
| 422 `X-Tenant-ID must be 1 to 64 letters, digits, '-' or '_'.` | Spaces, `:` or `*` in the tenant id | Use something like `acme` or `site-0042` |
