# Lesson 4.4: Caching LLM answers safely

> **In this lesson** you'll see how a Redis cache answers repeat questions without the model: exact and semantic matches, keys, tenant and version isolation, TTL and invalidation.
> **Time:** 12 min read + 5 min try-it · **You need:** Day 2's embeddings and cosine distance (Lessons 2.4 and 2.5), Day 3's `/diagnose`

## Why this matters

Every SLR 5500 technician who fits a fan module asks nearly the same question. Each `/diagnose` call costs about 2,200 tokens and, on live Gemini, about a second. A cache in front of the chain answers a repeat in under a millisecond for free. But a cache that answers *the wrong question*, or gives one customer's answer to another, is a bug you can't see. Today's cache is fast **and** safe.

## The idea

### Exact, then semantic

`answer_with_cache` (Lab 4.3) wraps the RAG chain:

```text
request -> exact key?    same tenant, index version, model, symptoms and question
                         (lower-cased, spaces squeezed)                    hit-exact
        -> semantic KNN? the nearest cached question by meaning, inside the same
                         tenant, version, model, symptoms and vector space,
                         at cosine distance <= 0.12                        hit-semantic
        -> miss:         run the chain, store the answer with a TTL        miss
```

An **exact-match cache** finds the same question after **normalization** ("  Fan  STOPPED " and "fan stopped" are equal). A **semantic cache** also finds a question with the same *meaning* in other words: "My amplifier's cooling fan has stopped..." for "The cooling fan on the amplifier stopped...". It compares the questions' embeddings, Day 2's vectors, with a **KNN** search (k nearest neighbors; here k = 1, the single closest cached question).

### The cache key

A **cache key** is the name an entry is stored under. Ours puts the parts you filter by first:

```text
fielddx:cache:v{version}:{tenant}:{sha256 of model + normalized question + symptoms}
fielddx:cache:v1:default:f8f7c9a2c0e741d9...
```

One entry is two Redis keys with that prefix: the response JSON as a plain string (for the exact `GET`), and a **hash** with `:vec` added (tags, the embedding and the response) that the vector index searches. Everything that changes the answer is in the key: a different model or symptom list is a different question.

### Isolation: tenant and source version

- **Tenant isolation.** A **tenant** is one customer (or one fleet) of a shared service. The `X-Tenant-ID` header names it (`default` if missing). The tenant is in every key and a filter on every search, so one tenant can never read another's cached answers. A tenant id must match `^[A-Za-z0-9_-]{1,64}$`; `acme:*` would sneak into a key pattern, so it gets a 422.
- **Source version.** An answer is only as fresh as the manuals it came from. Day 2's index keeps a version number, and `make index` bumps it when rows change. The version is in every key and filter, so after a re-index old entries are simply **unreachable**: no lookup ever finds them.

The KNN search runs inside a **TAG** filter (an exact-value field in the Redis index). The given `prefilter` builds it:

```text
(@tenant:{default} @version:{1} @model:{SLR5500} @symptoms:{cf24205b66fd61a4} @space:{gemini})
  =>[KNN 1 @embedding $vec AS distance]
```

`space` keeps Gemini vectors and local bag-of-words vectors apart: they come from different models, so their distances mean nothing to each other.

### The threshold: 0.12, measured

**Cosine distance** is 0 for the same direction and grows as meanings drift apart. `cache_semantic_threshold = 0.12` came from measuring the shipped Gemini vectors:

| Pair of questions | Distance |
| --- | --- |
| Typed paraphrases of a golden question | 0.016–0.018 |
| A clean voice transcript vs the typed question | 0.001–0.012 |
| A spoken rewording of g12 ("Three repeaters share one cabinet ...") | 0.108: same intent, a hit is right |
| The misheard noisy clip vs g13 | 0.140: a miss, so it gets its own answer |
| The two closest **different** golden questions | 0.283 |

0.12 sits in the gap: every same-intent pair is below it, every different question well above. The misheard clip lands just above, the safe side: an answer to what we *heard* is not reused for what was *asked*. A higher threshold saves more tokens and risks a wrong answer; a lower one is safer and saves less.

### Only good answers, never forever

- **Only store what's worth reusing.** `is_cacheable` (given) stores answered responses only: no declines, and nothing with a `recording-miss`, `model-output-invalid` or `guardrail-skipped` warning.
- **TTL.** A **TTL** (time to live) makes Redis delete a key by itself. Both keys get `cache_ttl_seconds = 3600`.
- **Invalidation.** **Invalidation** removes entries that are no longer valid. `invalidate(client, version)` deletes one version's keys; `make cache-invalidate` runs it for every old version. It walks keys with `SCAN` (a cursor, a few hundred at a time) and deletes with `UNLINK` (in the background). Never use `KEYS` in production: it blocks Redis while it reads every key.

### What the client sees

```text
X-Cache: hit-semantic            hit-exact | hit-semantic | miss | bypass
X-Cache-Distance: 0.0156         semantic hits: how close
X-Cache-Saved-Tokens: 2169       hits: the tokens this request didn't spend
Server-Timing: app;dur=0.9       milliseconds inside our endpoint
```

A hit returns the stored answer with a new `answerId`, `usage` at 0 tokens and `"cached": true`. A semantic hit also adds the warning `cache: reused the answer to a similar question (distance 0.016)`, because the answer was written for different words.

**The cache never breaks a request.** Redis has a 0.5 s timeout. If it's down, the cache is **bypassed** (`X-Cache: bypass`) and retried 15 s later. `bypass` also means `cache_enabled=false`, or Lab 4.3 isn't done yet.

### Redis 8 as a vector store

The given `ensure_index` creates the search index once with `FT.CREATE`: five TAG fields and a vector field (HNSW, COSINE, 768 dimensions), the same ideas as pgvector in Day 2. Redis then indexes every matching hash by itself. The **Redis Query Engine** that does this is built into Redis 8; older Redis versions don't have it.

> **Coming from C#:** This is `IDistributedCache` (or .NET 9's `HybridCache`) over Redis, with a key builder that includes the tenant and the data version, and `AbsoluteExpirationRelativeToNow` as the TTL.
> **Where it breaks:** A normal cache returns the value for the *same* key. A semantic cache returns the answer to a *different* question that looks close. That's a correctness decision, so the threshold is measured, every hit is labeled, and declines are never stored.

## See it

After Lab 4.3, Step 1, run this as `scratch.py` in `start/`. No Redis needed:

```python
from app.models.diagnosis import DiagnosisRequest
from app.services.cache import SemanticCache, exact_key
from app.services.embeddings import QueryVector

req = DiagnosisRequest(model="SLR5500", question="  The fan module STOPPED.  What now? ", symptoms=["FAN_FAIL"])
same = DiagnosisRequest(model="SLR5500", question="the fan module stopped. what now?", symptoms=["FAN_FAIL"])
print(exact_key(req, "default", 1))
print(exact_key(req, "default", 1) == exact_key(same, "default", 1))
print(exact_key(req, "acme", 2)[:40])
cache = SemanticCache(None, tenant="default", source_version=1)
print(cache.prefilter(req, QueryVector([0.0] * 768, "embedding", "precomputed")))
```

```text
fielddx:cache:v1:default:f8f7c9a2c0e741d9dedea234f316b3d0b2b2070cf9bba4f35b721959c3763f73
True
fielddx:cache:v2:acme:f8f7c9a2c0e741d9de
(@tenant:{default} @version:{1} @model:{SLR5500} @symptoms:{cf24205b66fd61a4} @space:{gemini})
```

Case and spaces don't matter. Tenant and version change the key's prefix, not its hash, so one `SCAN` pattern (`fielddx:cache:v1:*`) finds every key of version 1.

## Try it

1. Add `symptoms=["Status LED amber", "FAN_FAIL"]` to both requests, in different orders. Are the keys still equal? Why?
2. A cached answer was stored at version 1. You run `make index ARGS=--full` and the version becomes 2. Which line of `prefilter`'s output stops the old entry from matching?
3. Why would caching an `insufficient_evidence` answer be risky? (Think about what happens after someone adds the missing manual page.)

## Watch out

- **Your own paraphrase misses in `recorded` mode.** A question that isn't in the shipped query cache gets local vectors, misses the RAG recordings, and the fake model answers with `recording-miss`, which is never cached. Use the shipped demo questions, or `FIELDASSIST_LLM_PROVIDER=fake` to experiment (Lab 4.3, Step 6).
- **Forgetting the TTL on the `:vec` hash.** The exact key expires, the hash lives forever, and semantic hits keep serving the old answer.
- **`KEYS fielddx:cache:*` in code.** It blocks Redis for everyone. Use `scan_iter`.
- **Comparing Gemini and local vectors.** Different models, different spaces: the `space` tag keeps them apart.

## Recap

- Exact key first, then KNN 1 within a TAG filter, at cosine distance ≤ 0.12 (measured, not guessed).
- Tenant and source version are in every key and filter: no cross-tenant hits, no stale manuals.
- Only good answers are stored, everything has a TTL, and `make cache-invalidate` cleans old versions.
- Hits show `X-Cache`, the distance, the saved tokens and `usage.cached = true`.
- Redis down means `bypass`, never an error.

**Next:** [Lab 4.3: A cache in front of `/diagnose`](../labs/lab-4-3-semantic-cache/README.md)
