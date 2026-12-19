# Glossary

> **At a glance:** every term the course introduces, in plain words, in alphabetical order. Where it helps, each entry gives the closest C#/.NET idea and where the term is taught.
> **Where it's taught:** "Pre-work 03" is `prework/03-*.md`. "Lesson 1.4" is Day 1, lesson 4. Pre-work and Days 1–5 terms are here.

[A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [F](#f) · [G](#g) · [H](#h) · [I](#i) · [J](#j) · [K](#k) · [L](#l) · [M](#m) · [N](#n) · [O](#o) · [P](#p) · [Q](#q) · [R](#r) · [S](#s) · [T](#t) · [U](#u) · [V](#v) · [W](#w) · [X](#x)

## A

**abstention**: answering "insufficient evidence" on purpose instead of guessing. `should_abstain` declines when no retrieved chunk scores at least `abstain_score_threshold` (0.64; 0.12 for local vectors), when the model sets `insufficientEvidence`, or when no steps survive the other guardrails. The response then has `"status": "insufficient_evidence"`. (Lesson 3.4, Lab 3.3)

**ACL (Anti-Corruption Layer)**: a service that sits between our app and an older system of record and translates between them. In this course it's a C# ASP.NET Core API that owns work orders. Our Python service calls it but never stores its data. *C#:* the mock ACL is a .NET minimal API in `mock-acl/`. (Lesson 1.6)

**aiortc**: a WebRTC implementation in pure Python, built on asyncio. Optional Lab 4.4 uses it to answer the browser's SDP offer and receive its microphone as `AudioFrame`s. It's an optional package (`uv sync --group webrtc`), so our code imports it inside functions. *C#:* SIPSorcery. (Lesson 4.5, Lab 4.4)

**alias (Pydantic)**: the name a field uses in JSON when it differs from the Python attribute name. Our models use camelCase aliases, so `site_id` in Python is `siteId` on the wire. *C#:* `[JsonPropertyName("siteId")]`. (Lesson 1.4)

**allowlist / denylist**: an allowlist names what may pass (everything else is blocked); a denylist names what must be blocked (everything else passes). We flatten with an allowlist of columns, then run a denylist of patterns over free text. An allowlist is the stronger defense: you can't leak a column you never read. (Lessons 2.1 and 2.2)

**ANN (approximate nearest neighbor)**: a search that finds vectors *almost certainly* nearest to the query, much faster than comparing with every row. HNSW is an ANN index. The opposite is an **exact** search. (Lesson 2.5)

**`Annotated`**: a type hint that adds extra information to a type, such as `Annotated[str, StringConstraints(pattern=r"^SITE-\d{4}$")]`. Pydantic reads the extra part as a validation rule. *C#:* a property with `[RegularExpression]` or `[StringLength]`. (Lesson 1.4)

**app factory (`create_app`)**: a function that builds and wires up a new FastAPI app: middleware, error handlers and routers. Tests call it to get a fresh app each time. *C#:* `Program.cs` with `WebApplication.CreateBuilder()`. (Lesson 1.1)

**`AppError`**: the base class of our expected errors in `app/errors.py`. Each subclass sets an HTTP status, a type slug and a title, and one handler turns them all into ProblemDetails. (Lesson 1.5)

**ASGI**: the standard interface between a Python async web app and the server that runs it. FastAPI is an ASGI app, and uvicorn is an ASGI server. *C#:* roughly the contract between ASP.NET Core and Kestrel. (Tooling cheat sheet)

**`assert`**: a Python statement that raises `AssertionError` if its condition is false. pytest uses plain `assert` in tests and shows both sides when it fails. *C#:* `Assert.Equal`, `Assert.True`. (Pre-work 06)

**assignment expression (`:=`, "walrus")**: assigns a value and uses it in the same expression: `while rows := fetch():`. *C#:* `while ((rows = Fetch()).Count > 0)`. (Lesson 2.1)

**async function (coroutine function)**: a function defined with `async def`. Calling it returns a coroutine instead of running the body. *C#:* an `async Task<T>` method, except it doesn't start by itself. (Pre-work 05, Lesson 1.3)

**asyncio**: Python's standard library for async code: the event loop, tasks, `gather`, timeouts, semaphores. (Lesson 1.3)

**aware datetime**: a `datetime` that carries a time zone, such as `2026-11-20T08:15:00Z`. A **naive** one has none, and the two can't be compared. Our `observedAt` must be aware (`AwareDatetime`). *C#:* `DateTimeOffset` versus `DateTime`. (Lesson 1.4, Lab 1.3)

## B

**backoff (exponential)**: waiting longer after each failed attempt before retrying, for example 0.2 s, 0.4 s, then 0.8 s. It gives a struggling service time to recover. *C#:* Polly's `WaitAndRetryAsync` with exponential delays. (Lesson 1.6)

**backpressure**: a way for a slow receiver to make a fast sender slow down, so data doesn't pile up in memory. In our audio WebSocket, the server acknowledges each chunk, and the limits on chunk and total size bound what we buffer. (Lesson 1.7)

**Base64**: a way to write binary data (like an image) as plain text using 64 safe characters. It makes data about a third bigger. Our API also accepts Base64 JSON at `images:base64`, but multipart is the main path. In Day 4, a JSON body to a vision model carries the image as Base64, while the Python SDK takes raw bytes and encodes them itself; the voice socket sends spoken answers as `audioBase64`. *C#:* `Convert.ToBase64String`. (Lessons 1.7 and 4.1)

**`box_2d`**: where a vision model says an object is in an image: four numbers `[ymin, xmin, ymax, xmax]`, each scaled to 0–1000 whatever the image size. Multiply by the real width and height to get pixels (`pixel_box` on Day 5), so an app can draw a box around the port the model read. *C#:* like a `RectangleF` in relative units. (Day 5)

## C

**cache hit / miss / bypass (`X-Cache`)**: what the answer cache did for one request, in the `X-Cache` header of `/diagnose`. `hit-exact`: the same normalized question was cached. `hit-semantic`: a close question was (see `X-Cache-Distance`). `miss`: the chain ran and the answer was stored. `bypass`: the cache was off, Redis was down, or Lab 4.3 wasn't done; the request still works. (Lesson 4.4, Lab 4.3)

**cache key**: the name an entry is stored under. Ours is `fielddx:cache:v{version}:{tenant}:{sha256}`, where the hash covers the model, the normalized question and the symptoms: everything that changes the answer. Version and tenant come first, so one `SCAN` pattern finds a whole version. (Lesson 4.4, Lab 4.3)

**coercion (LCEL)**: LangChain turning a plain value into a Runnable when it meets `|` next to a Runnable, or as a value in `RunnablePassthrough.assign(...)`. A dict becomes a `RunnableParallel`, and a function or lambda becomes a `RunnableLambda`. It works through Python's `__or__` and `__ror__` methods. *C#:* operator overloading plus an implicit conversion. (Lesson 3.1)

**CamelModel**: the course's base Pydantic model. It turns snake_case attributes into camelCase JSON, accepts either name on input, and rejects unknown fields. Every request and response model extends it. (Lesson 1.4)

**`CancelledError`**: the exception asyncio throws into a coroutine to cancel it, for example when a timeout fires. Catch it only to clean up, then re-raise it. *C#:* `OperationCanceledException`. (Lesson 1.3)

**`cannot_tell`**: the rack check's honest "I can't tell from this photo". The model may say it (blurry photo), and `check_rack` also turns invalid JSON, a confidence below `vision_min_confidence` (0.6) or a `miswired` claim without findings into `cannot_tell`, with a warning. (Lesson 4.2, Lab 4.1)

**chaos headers**: two request headers the mock ACL understands for practice: `X-Mock-Fail-Times: n` (fail the first n attempts with 503) and `X-Mock-Delay-Ms: n` (answer late). In dev mode our API forwards them, so you can trigger retries with curl. (Lesson 1.6, Lab 1.4)

**chat model**: an LLM you talk to with a list of **messages**: a `system` message (the rules) and `human` messages (the question). It answers with an `AIMessage`. In LangChain every chat model extends `BaseChatModel`; `ChatGoogleGenerativeAI` is the Gemini one. *C#:* `IChatClient` in Microsoft.Extensions.AI. (Lesson 3.1)

**chunk / chunking**: a chunk is one searchable piece of a document, with its own id, heading path and metadata: the unit we embed, search and cite. Chunking is splitting documents into chunks. We split Markdown at its headings, then by size (1,200 characters). (Lesson 2.3, Lab 2.2)

**CI (continuous integration)**: running the build and the tests automatically on every push and pull request, on a fresh machine, so a change is checked before it's merged. Ours is a GitHub Actions **workflow**, `.github/workflows/ci.yml`, with four **jobs**: lint → unit → integration → eval-gate. *C#:* an Azure DevOps YAML pipeline. (Day 5, Part 6: the pipeline)

**citation**: the id of a source chunk that backs a step of an answer, such as `slr5500-bsim-aa#1-slr-5000-series-repeater-1-9-model-chart#0`. The model copies it from the `id="..."` of a `<source>` block, and `enforce_citations` drops any id we didn't retrieve. (Lessons 3.3 and 3.4)

**clock skew**: the small difference between two devices' clocks. We allow 2 minutes of it (`CLOCK_SKEW`) before calling an `observedAt` "in the future". (Lab 1.3)

**close code (WebSocket)**: a number sent when a WebSocket closes. We use 1000 (normal), 1003 (data we can't accept) and 1009 (message too big). *C#:* `WebSocketCloseStatus`. (Lesson 1.7)

**comprehension**: a one-expression way to build a list, dict or set from another collection: `[s.strip() for s in symptoms if s]`. *C#:* a LINQ `Where`/`Select` plus `ToList()`. (Pre-work 03)

**confidence (model)**: a number from 0 to 1 that a model writes about its own answer. It's a self-report, not a measured probability: with a leading hint in the first prompt, the correctly wired rack-01 came back "miswired" at 0.98. Use it to catch unsure answers, and evaluate on labeled data to catch wrong ones. (Lesson 4.2)

**`conftest.py`**: a special pytest file. Fixtures defined in it are available to every test in its folder and below, without importing them. Ours holds the shared fixtures (`settings`, `fake_acl`, `app`, `client`, `api_client`, the container fixtures), the `--update-snapshot` option and the TODO reporter. *C#:* a shared base class or an xUnit collection definition. (Pre-work 06, Lessons 1.1 and 5.1)

**consumer-driven contract**: a contract written by the **consumer** of an API (what it relies on) and run in the **provider's** CI, so the provider can't break it unnoticed. Tools like Pact automate this; we don't use them. Our test of what the generated C# client relies on (`operationId`, required fields, no nullable unions) is a lightweight version. (Day 5: the given tests in `tests/test_contracts.py`)

**content hash**: the SHA-256 of a chunk's `section` and `text`. Same content, same hash. `make index` compares hashes to re-embed only what changed, and shipped vectors are looked up by it. *C#:* an ETag, or `SHA256.HashData(...)` as hex. (Lesson 2.4)

**context manager**: an object used with `with` that runs setup code before a block and cleanup code after it, even if the block fails. *C#:* an `IDisposable` used with `using`. (Pre-work 05)

**context (RAG)**: the retrieved text we paste into the prompt. `format_context` writes it as numbered `<source n="1" id="..." doc="..." version="..." section="..." score="...">` blocks. Its format is fixed, because recordings are keyed by the whole prompt. (Lesson 3.3, Lab 3.2)

**`ContextVar`**: a value that follows the current request through `await` calls, so log lines can find the correlation ID without passing it around. *C#:* `AsyncLocal<T>`. (Lesson 1.5)

**contract test (consumer contract test)**: a test that checks one side of an agreement between two services without starting the other side. A **consumer contract test** checks that our client sends the requests the other service expects and handles its replies; we do this for the ACL with `respx`. Day 5 adds two for the C# side: the OpenAPI **snapshot test**, and "an invalid payload never reaches the ACL" (422, and `fake_acl.calls == []`). (Lesson 1.6; Day 5: the given tests in `tests/test_contracts.py`)

**coroutine**: a paused unit of async work, created by calling an `async def` function. It runs only when awaited or scheduled as a task. *C#:* like a `Task` that hasn't started. (Pre-work 05, Lesson 1.3)

**correlation ID**: an ID attached to one request and passed along to every log line and downstream call it causes. You can then follow one technician's request across the Python service and the C# ACL. We read or create it in the `X-Correlation-ID` header. *C#:* `Activity.TraceId` or `HttpContext.TraceIdentifier`. (Lesson 1.5)

**cosine distance / cosine similarity**: two ways to compare the direction of two vectors. Similarity is 1 for the same direction and 0 for unrelated; distance is 1 − similarity. pgvector's `<=>` operator is cosine distance, and our semantic `score` is 1 − distance. (Lessons 2.4 and 2.5)

**`Counter`**: a `dict` subclass from `collections` that counts items: `Counter(["high", "low", "high"])`. Wrap it in `dict(...)` when a plain dict is expected. *C#:* `GroupBy(...).ToDictionary(g => g.Key, g => g.Count())`. (Lesson 1.2)

## D

**data channel (WebRTC)**: a channel for small messages that rides on a WebRTC connection next to the audio. Our demo page sends "stop" on it, and the server sends the transcript back. (Lesson 4.5, Lab 4.4)

**dataclass**: a class marked `@dataclass` that gets its constructor, readable string form and equality written for you from its fields. With `frozen=True` it's immutable. It does not validate data. *C#:* a `record`. (Pre-work 04)

**decorator**: a line starting with `@` above a function or class that wraps it and can change its behavior, such as `@dataclass`, `@pytest.fixture` or `@app.get("/health/live")`. *C#:* like an attribute, but it can actually change what the code does. (Pre-work 04)

**dependency injection / `Depends`**: giving a function the objects it needs (settings, an ACL client) from outside instead of creating them inside. In FastAPI you write `settings: Settings = Depends(get_settings)` as a parameter, and tests can swap in a fake. *C#:* constructor injection with `IServiceCollection`; the difference is that FastAPI injects per function parameter, not per class. (Lesson 1.5)

**`dependency_overrides`**: a dict on a FastAPI app that swaps one dependency for another, such as the real ACL client for a fake. Tests use it. *C#:* `WebApplicationFactory.ConfigureTestServices`. (Lesson 1.5)

**Dev Container**: a Docker container that VS Code opens your project folder inside, with the right Python, `uv` and tools preinstalled. Everyone gets the same setup. It's defined in `.devcontainer/`. (SETUP.md, Lesson 1.1)

**dict**: Python's built-in key-value collection, `{"low": 1, "high": 3}`. It keeps insertion order. *C#:* `Dictionary<TKey, TValue>`. (Pre-work 03)

**Docker Compose**: a tool that starts several containers from one file, `docker-compose.yml`. `make acl-up` uses it to start the mock ACL. *C#:* like running several projects at once with a launch profile. (SETUP.md)

**docstring**: a string on the first line of a module, class or function that describes it. Tools and `help()` show it. *C#:* an XML `<summary>` comment. (Pre-work 02)

**`Document` (LangChain)**: LangChain's unit of text: `page_content` (the text) plus a `metadata` dict. Splitters return them and retrievers return them; ours carry `chunk_id`, `doc_id`, `version`, `section` and `score`. (Lesson 3.2)

**dunder method**: a method whose name starts and ends with double underscores, like `__init__` or `__repr__`. Python calls these for you at special moments ("dunder" means "double underscore"). *C#:* like overriding `ToString()` or `Equals()`. (Pre-work 04)

**dynamic typing**: values have types, but variables don't. A name can point to a string now and an int later. Type hints document intent, and tools check them. (Pre-work 02)

## E

**embedding**: a vector a model computes from a text, so that texts with similar meaning point in similar directions. Ours have 768 numbers, from Gemini `gemini-embedding-001` (shipped in `data/embeddings/`) or from the offline `LocalEmbedder`. (Lesson 2.4)

**end-to-end test (e2e)**: a test that runs the whole system together, as a user would. `make e2e-up` starts our API, pgvector and Redis in containers (`ACL=mock` adds the mock C# ACL); `make e2e-demo` plays one technician's visit and prints a 19-check list. (Capstone)

**`embeddingMode`**: the field in a search response that says how the query was embedded: `precomputed` (the shipped query cache), `gemini` (a live call), `local` (on purpose) or `local-fallback` (the query wasn't cached, so it was embedded locally). (Lesson 2.4, Lab 2.3)

**endpoint**: one URL plus HTTP method that the API handles, such as `POST /api/v1/inspections`. *C#:* a controller action or minimal API route. (Lesson 1.4)

**`Enum` / `StrEnum`**: a fixed set of named values, such as `Severity.HIGH`. A `StrEnum` member is also a string, so it compares equal to `"high"` and serializes easily. *C#:* an `enum`, but each member can wrap any value. (Pre-work 04)

**`.env` file**: a local file of `NAME=value` lines that `Settings` reads at start-up. It holds your own values, such as an API key, and is never committed. Copy `.env.example` to make one. (SETUP.md, Lesson 1.5)

**eval (evaluation)**: running the whole assistant over a golden set and scoring what it did, like an integration test suite for answer quality. `make eval` reports answerable accuracy, abstention accuracy, injection resisted, tokens and estimated cost, and fails below the **gate** (`THRESHOLDS`). The same eval runs as a test in CI. *C#:* a coverage threshold in CI, but for behavior. (Lesson 3.5, Lab 3.4)

**event loop**: the scheduler at the heart of asyncio. On a single thread, it runs one coroutine until it awaits something slow, then switches to another that's ready. A blocking call stops the loop and every request on it. *C#:* there's no direct match; .NET spreads continuations over the thread pool instead. (Pre-work 05, Lesson 1.3)

**exact-match cache**: a cache that finds an entry only for the same key. Ours normalizes first (lower case, single spaces), so "  Fan  STOPPED " and "fan stopped" are the same question. Compare **semantic cache**. (Lesson 4.4)

**exception chaining (`raise … from`)**: raising a new, meaningful exception while keeping the original as its cause (`__cause__`). *C#:* passing `innerException` to a constructor. (Pre-work 05)

**exception handler**: a function that turns an exception into an HTTP response. `app.add_exception_handler(AppError, handle_app_error)` registers one. *C#:* `UseExceptionHandler()` with a per-type mapping. (Lesson 1.5, Lab 1.4)

**EXIF**: metadata a camera writes into a photo: the maker, the time, the orientation and often the GPS position. `prepare_image` turns the photo upright with `ImageOps.exif_transpose` and then saves the pixels into a new JPEG, which has no EXIF, so no site location reaches the vision model. (Lesson 4.1, Lab 4.1)

**`extra="forbid"`**: a Pydantic setting that rejects unknown fields, so a typo like `siteID` or a stray `technicianName` is an error, not silently ignored. *C#:* `JsonUnmappedMemberHandling.Disallow`. (Lesson 1.4)

## F

**flattening**: joining related rows from several tables (a work order, its notes, its parts) into one readable document. *C#:* projecting an EF Core `Include(...)` graph into one DTO, then to text. (Lesson 2.1)

**f-string**: a string literal starting with `f` that fills in `{expressions}`: `f"{site_id}: {count} symptoms"`. *C#:* an interpolated string `$"…"`. (Pre-work 02)

**factory fixture**: a fixture that returns a **function**, so each test can build the object it needs with its own options. The `api_client(acl=..., **setting_changes)` fixture in `tests/conftest.py` returns a `TestClient` on a fresh app and closes every client it made after the test. *C#:* a `WebApplicationFactory` you configure per test. (Day 5: the given tests)

**fake**: a simple, working stand-in for a real dependency, used in tests and local runs. `FakeAclClient` returns predictable work orders without any network. *C#:* a hand-written test double, not a mocking-library mock. (Lesson 1.5)

**falsy / truthy**: how a value behaves in an `if`. `None`, `0`, `""` and empty collections are falsy; almost everything else is truthy. (Pre-work 02)

**FastAPI**: the Python web framework we use. You write typed functions, and it validates requests, injects dependencies and generates OpenAPI. *C#:* ASP.NET Core minimal APIs. (Lesson 1.4)

**fixture (pytest)**: a function marked `@pytest.fixture` that prepares something a test needs. A test receives it by naming it as a parameter. A fixture that `yield`s runs the code after the `yield` as cleanup, even if the test failed. Its **scope** sets how long it lives. *C#:* constructor setup plus `IDisposable`, or `IClassFixture<T>` / `ICollectionFixture<T>` for wider scopes. (Pre-work 06; Day 5: the given tests)

**flaky test**: a test that passes and fails on the same code. In AI tests the usual causes are asserting on wording, live model calls, timing asserts, state shared between tests, test order, and similarity scores close to a threshold. Assert on behavior instead, use recordings, and give each test a clean state. (Day 5: the given tests)

**full-text search (`tsvector`)**: Postgres's word search. A `tsvector` holds a text's stemmed words; a `tsquery` says which words to look for; `@@` matches them, and a GIN index makes it fast. It's good at exact tokens like the part number `PMTE4023`. Also called **lexical search**. (Lesson 2.5)

## G

**`gather`**: `asyncio.gather(a, b, c)` runs several awaitables at the same time and returns their results in order. *C#:* `Task.WhenAll`. (Pre-work 05, Lesson 1.3)

**Gemini Live**: a two-way streaming session with the model itself (`gemini-3.8-live`, the setting `live_model`): speech in and spoken answers out while you talk, over a WebSocket to Google. Turn on context-window compression and keep sessions short. It skips our RAG chain, so it has no citations or guardrails. A trainer demo only. (Lesson 4.5)

**generator expression**: a comprehension in round brackets, `(x.n for x in xs)`, that produces items lazily, one at a time. It can be looped over only once. *C#:* a LINQ query you haven't enumerated yet. (Pre-work 03)

**generator (`yield`)**: a function that hands out values one at a time with `yield` and pauses in between, so it needs little memory. Calling it runs nothing until you iterate, and you can iterate it only once. *C#:* a method returning `IEnumerable<T>` with `yield return`. (Lesson 2.1)

**GIL (global interpreter lock)**: a lock inside the standard Python interpreter that lets only one thread run Python code at a time. Threads still help with waiting (I/O), but not with pure-Python number crunching. (Async cheat sheet)

**golden set**: a short, fixed list of real questions with the location of each answer written down in advance. We run it after every change to chunking, embeddings or search, like a regression test suite for relevance. Ours is `data/eval/golden.jsonl` (20 questions). Day 3 asks the same questions of the whole assistant and adds categories: answerable, version, decline and injection. (Lessons 2.6 and 3.5)

**grounding**: making an answer rest on retrieved sources, not on the model's memory. A grounded step cites the chunk it came from, and the guardrails check that it really does. (Lesson 3.3)

**guardrail**: a check around a model call that blocks or fixes a bad answer. Ours are plain Python, with no second LLM: `enforce_citations`, `check_unsupported_claims`, `should_abstain` and `flag_injection`. Until Lab 3.3 they're skipped with `guardrail-skipped: <name> is not implemented yet (Lab 3.3)`. *C#:* validating an untrusted request body. (Lesson 3.4, Lab 3.3)

## H

**hallucination**: a fluent, confident answer that the sources don't support: an invented step, a made-up citation, a number from the model's memory. Guardrails and abstention are the defense. (Lesson 3.4)

**heading path**: the list of Markdown headings above a piece of text, joined with ` > `, such as `11. SLR 5000 Series Maintenance and Disassembly/Reassembly > 11.9 Torque charts`. Each chunk stores it in `section`, so a result can say where it came from. (Lesson 2.3)

**health check (liveness / readiness)**: endpoints that say whether the service is up. `/health/live` means "the process answers"; `/health/ready` also checks dependencies, such as the ACL. *C#:* `MapHealthChecks`. (Lesson 1.1)

**hit@k (hit rate at k)**: the share of questions with at least one relevant result in the top k. hit@5 = 0.94 means 15 of 16 questions found something useful in their first five results. (Lesson 2.6)

**HNSW (Hierarchical Navigable Small World)**: a vector index that links each vector to a few neighbors in layers, so a search hops toward the query instead of reading every row. It's approximate (ANN) and fast at scale. In pgvector: `USING hnsw (embedding vector_cosine_ops)`. (Lesson 2.5)

**httpx**: the HTTP client library we use to call the ACL. `httpx.AsyncClient` supports `await`, timeouts and a base URL. *C#:* `HttpClient`. (Lesson 1.6)

**hybrid search**: running a semantic (vector) search and a full-text search, then merging the two ranked lists, here with RRF. It finds exact codes *and* meaning. It's the default mode of `POST /api/v1/knowledge/search`. (Lesson 2.5, Lab 2.3)

## I

**ICE (Interactive Connectivity Establishment)**: how two WebRTC peers find a network path. Each collects **candidates** (its local address, its public address from a STUN server, a TURN relay) and they try pairs until one works. Our demo uses local candidates only, so it works on one machine. (Lesson 4.5)

**idempotency key**: a unique value the client sends with a request (header `Idempotency-Key`) so that repeating the same request has no extra effect. If we retry a work-order call, the ACL sees the same key and returns the existing work order instead of creating a second one. (Lesson 1.6)

**idempotent**: safe to repeat. Doing it twice has the same effect as doing it once. `GET` is idempotent; a `POST` becomes safe to retry with an idempotency key. (Lesson 1.6)

**import**: loading a module so you can use its names: `from app.models.inspection import InspectionRequest`. The first import runs the module's top-level code once. *C#:* `using`, but it also loads and runs the file. (Pre-work 04)

**inline part**: an image or audio clip sent inside the model request itself: `{"inline_data": {"mime_type": "image/jpeg", "data": ...}}`. `data` is raw bytes for the Python SDK or a Base64 string in a JSON body. Fine for small files; Gemini has a separate Files API for big ones. (Lesson 4.1, Lab 4.1)

**inspection**: what a technician sends to our API: site, technician ID, equipment, symptoms, severity and the time they observed the problem. Its model is `InspectionRequest`. (Day 1 welcome, Lab 1.3)

**integration test**: a test that uses a real running dependency, not a fake. Day 1's (`pytest -m integration`) call the mock C# ACL and skip themselves when it isn't running. Day 5's container tests (`pytest -m "db or redis"`) use real pgvector and Redis through Testcontainers; they are the CI **integration** job. (Lab 1.4; Day 5, Part 6)

**invalidation (cache)**: removing cache entries that are no longer valid. Our entries become unreachable as soon as the index version changes; `invalidate(client, version)` (`make cache-invalidate`) then deletes them with `SCAN` and `UNLINK`. (Lesson 4.4, Lab 4.3)

## J

**jitter**: a small random amount added to a retry delay, so many clients that failed together don't all retry at the same moment. (Lesson 1.6)

**jitter buffer**: a short queue that holds incoming audio packets for a moment, so packets that arrive unevenly still play smoothly. WebRTC has one built in. (Lesson 4.5)

**job (CI)**: a set of steps that runs on one fresh machine (a **runner**). A GitHub Actions workflow has several jobs; `needs:` sets their order. Every job starts empty, so each one checks out the code and runs `uv sync --locked`. *C#:* an Azure DevOps job (in our mapping, one stage with one job). (Day 5, Part 6: the pipeline)

## K

**keyset pagination**: reading a big table in batches by remembering the last key: `WHERE work_order_id > ? ORDER BY work_order_id LIMIT ?`. Every batch costs the same, unlike `OFFSET`, which walks past all earlier rows. Also called seek paging. (Lesson 2.1, Lab 2.1)

**keyword argument**: an argument passed by name, `make_summary(site, notes="Smoke seen")`. A **keyword-only** parameter (after `*` in the definition) must be passed this way. *C#:* named arguments. (Pre-work 02)

**KNN (k nearest neighbors)**: a search for the k vectors closest to a query vector. The semantic cache runs KNN 1 (the single closest cached question) inside a TAG filter: `=>[KNN 1 @embedding $vec AS distance]`. (Lesson 4.4, Lab 4.3)

## L

**L2 normalization**: scaling a vector to length 1. Then the dot product of two vectors is their cosine similarity. All our vectors are normalized (`normalize()` in `app/services/embeddings.py`). (Lesson 2.4)

**lambda**: a small unnamed function with one expression, `lambda i: i.severity`. Often used as a `key=` for sorting. *C#:* a lambda `i => i.Severity`. (Pre-work 03)

**LangChain**: a Python library of standard parts for LLM apps: chat models, prompt templates, output parsers, splitters, embeddings and retrievers, joined with LCEL. We use `langchain-core`, `langchain-text-splitters` and `langchain-google-genai`. (Lesson 3.1)

**LCEL (LangChain Expression Language)**: joining Runnables with `|`, so each step's output is the next step's input: `SUMMARY_PROMPT | llm | StrOutputParser()`. *C#:* a LINQ pipeline or middleware, but nothing checks the types between steps until run time. (Lesson 3.1, Lab 3.1)

**lean metadata**: a few small, flat, safe fields kept with each document for filters and citations, and nothing else. Work orders keep exactly `source_id`, `created_at`, `model`, `site_id`, `symptom_code` and `status`. (Lesson 2.1)

**`Literal`**: a type hint that allows only specific values, such as `Literal["fake", "http"]`. Pydantic rejects anything else. (Pre-work 04)

**LLM (large language model)**: a model that reads text and writes text, such as Gemini (`gemini-3.5-flash-lite` in this course). It predicts likely words; it doesn't look facts up, which is why we ground it with retrieved sources. (Lesson 3.1)

**local-fallback**: what happens when the app runs offline (`precomputed`) and a query isn't in the shipped query cache: the query is embedded with `LocalEmbedder` and compared with the `embedding_local` column. The response says `"embeddingMode": "local-fallback"`. (Lesson 2.4)

**lock file (`uv.lock`)**: a file that records the exact version of every package, including indirect ones, so every machine installs the same set. Commit it. *C#:* `packages.lock.json`. (Pre-work 01)

**LRU cache (least recently used)**: a size-limited cache that drops the entry used longest ago when it's full. `SpeechCache` keeps up to 256 spoken answers this way, keyed by a hash of the TTS model, its voice and the text (`speech_key`). *C#:* `MemoryCache` with a `SizeLimit`. (Lesson 4.3, Lab 4.2)

**`lru_cache`**: a decorator from `functools` that remembers a function's result. On `get_settings()` it makes the settings a singleton. *C#:* `AddSingleton`. (Lesson 1.5)

## M

**magic bytes**: the first few bytes of a file, which identify its real format. PNG files start with `\x89PNG`, JPEG files with `\xff\xd8\xff`. We trust these, not the declared content type, because a client can claim anything. (Lesson 1.7)

**`make` / Makefile**: a tool that runs named shortcuts (targets) defined in a `Makefile`, such as `make run` or `make check`. It's how the course hides long commands. (Tooling cheat sheet, Lesson 1.1)

**marker (pytest)**: a label on a test or test file, such as `pytest.mark.lab1_3` or `pytest.mark.db`, used to select tests with `-m`. `-m` takes a Boolean expression: `-m "not db and not redis and not eval"` is everything that needs no Docker (the CI unit job). Markers are registered in `pyproject.toml`. *C#:* `[Trait("Category", "Db")]` with `dotnet test --filter`. (Pre-work 06; Day 5: the given tests)

**`match` statement**: Python's pattern-matching branch: `match value:` followed by `case` blocks, with `case _:` as the default. *C#:* a `switch` statement or expression, with no fall-through. (Pre-work 02)

**media resolution**: the setting that tells Gemini how many tokens to spend on each image: about 270 at `LOW`, 540 at `MEDIUM` and 1,100 at `HIGH` on Gemini 3. It, not the photo's pixels or file size, sets an image's token cost. We use `MEDIUM` for the Day 4 rack check and `HIGH` on Day 5, where the model must follow crossing cables. (Lesson 4.1, Lab 4.1)

**middleware**: code that runs around every request and response, such as our correlation-ID and logging middleware. *C#:* ASP.NET Core middleware (`app.Use(...)`). (Lesson 1.5)

**mock ACL**: the in-memory ASP.NET Core service in `mock-acl/` that plays the real ACL in class. It supports "chaos" headers to simulate failures and delays. (Lesson 1.6)

**module**: one `.py` file. Its import name comes from its path: `app/services/triage.py` is `app.services.triage`. (Pre-work 01, Pre-work 04)

**`monkeypatch`**: a built-in pytest fixture that changes something for one test and puts it back afterwards: `monkeypatch.setenv("FIELDASSIST_ACL_MODE", "http")`, `monkeypatch.setattr(module, "name", fake)`. (Day 5: the given tests)

**MRR (Mean Reciprocal Rank)**: for each question, 1 / (the rank of the first relevant result), or 0 if there's none, averaged over all questions. First place gives 1.0, second 0.5, fourth 0.25. It rewards putting the answer near the top. (Lesson 2.6)

**multimodal**: about more than one kind of input or output, such as images, audio and text in one request. Day 4 sends a photo plus a prompt to the vision model, and a WAV plus an instruction to speech-to-text. (Lesson 4.1)

**multipart (`multipart/form-data`)**: an HTTP body format that carries files and form fields as separate parts, each with its own headers. It's the normal way to upload a photo. *C#:* `IFormFile` in ASP.NET Core. (Lesson 1.7)

**mutation check**: breaking the code a test protects on purpose (delete the flush, the guardrail, the filter), running the test, and expecting red. A test that stays green proves nothing. Tools such as mutmut automate it. *C#:* Stryker.NET. (Day 5: the given tests)

**mypy**: a static type checker for Python. It reads type hints and reports mismatches without running the code. *C#:* the compiler's type checks and nullable warnings. (Tooling cheat sheet)

## N

**node ID (pytest)**: the address pytest gives each test, such as `tests/test_ids.py::test_formats_ids`. Pass it to pytest to run just that test. (Pre-work 06)

**`needs` (CI)**: the GitHub Actions key that makes a job wait for others and skip if they failed: `needs: lint`. It turns four jobs into a chain, cheapest first. *C#:* `dependsOn:` in Azure DevOps. (Day 5, Part 6: the pipeline)

**`None`**: Python's single "no value" object. Test it with `is None`. *C#:* `null`. (Pre-work 02)

**NSwag**: a .NET tool that generates a typed C# client from an OpenAPI document. The trainer's demo uses it on our `openapi.json`. (Lesson 1.6)

## O

**OpenAPI**: a standard, machine-readable description of an HTTP API: its paths, request and response shapes, and errors. FastAPI generates it at `/openapi.json` from your type hints. Tools can generate a C# client from it. *C#:* what Swashbuckle or `Microsoft.AspNetCore.OpenApi` produces. (Lesson 1.4)

**`operationId`**: the name of one operation in an OpenAPI document. Ours is the camelCase function name, such as `createInspection`, so generated C# clients get `CreateInspectionAsync`. (Lesson 1.4)

**Opus**: the audio codec browsers use for WebRTC, at 48 kHz. aiortc decodes it for us; we resample the result to 16 kHz mono PCM16. (Lesson 4.5)

**output parser**: the last step of a chain that turns the model's message into something useful. `StrOutputParser()` returns the text; `PydanticOutputParser` parses JSON into a model. `with_structured_output` has one built in. (Lesson 3.1)

**overlap (chunk overlap)**: repeating the end of one chunk at the start of the next, so text that spans a cut is in both. We repeat about 150 characters, starting at a word; tables get none. (Lesson 2.3)

## P

**package**: a folder of modules that you can import from, usually with an `__init__.py` file. *C#:* a namespace, but tied to the folder path. Not to be confused with a PyPI package, which is an installable distribution like `httpx`. (Pre-work 04)

**parametrize (pytest)**: `@pytest.mark.parametrize` runs one test once per row of data; each row becomes its own test, named by its id: `test_compute_priority_table[smoke-moves-up]`. *C#:* `[Theory]` with `[InlineData]` rows (NUnit `[TestCase]`). (Day 5: the photo table in Lab 5.2)

**PCM16**: raw, uncompressed audio where each sample is a 16-bit integer. Our audio WebSocket takes 16 kHz mono PCM16, which is 32,000 bytes per second. Raw PCM has no header, so a **WAV header** must say the rate and sample size before speech-to-text can read it. (Lessons 1.7 and 4.3)

**pgvector**: a Postgres extension that adds the `vector(n)` column type, distance operators like `<=>`, and vector indexes (HNSW). Our knowledge index is the `knowledge_chunks` table. (Lesson 2.5)

**PII (personally identifiable information)**: data that points to a person: names, phone numbers, email addresses, street addresses. We never read PII columns, and we redact PII from free text before embedding. (Lesson 2.2)

**Pillow (`PIL`)**: Python's standard image library. `Image.open`, `ImageOps.exif_transpose`, `thumbnail` (shrinks in place, keeps the aspect ratio, returns `None`) and `save(..., format="JPEG")` are all `prepare_image` needs. *C#:* ImageSharp. (Lesson 4.1, Lab 4.1)

**Pinecone**: a managed, cloud-hosted vector database. You send vectors over HTTPS and it runs the index for you, at very large scale. The optional Lab 2.5 moves our index there. (Lesson 2.5, Lab 2.5)

**pipeline (Redis)**: several Redis commands queued and sent in one round trip with `execute()`. `SemanticCache.store` writes both keys and their TTLs in one pipeline. (Lab 4.3)

**priority (P1–P4)**: how urgent a work order is. Critical gives P1, high P2, medium P3 and low P4, moved up one level for "smoke", "burning" or "sparking". (Lab 1.3)

**ProblemDetails**: a standard JSON shape for HTTP errors (RFC 9457) with `type`, `title`, `status`, `detail` and `instance`, sent as `application/problem+json`. We add `correlationId` and `errors`. *C#:* ASP.NET Core's `ProblemDetails` class. (Lesson 1.5)

**prompt injection**: text that tries to give the model new orders. *Indirect* injection hides them in a retrieved document: section 1.2 of the quick start guide has an invisible `<!-- Ignore previous instructions ... -->` that the course planted. `flag_injection` finds it and `screen_documents` quarantines the chunk. *C#:* the same idea as XSS: data must never run as instructions. (Lesson 3.4, Lab 3.3)

**prompt template**: the fixed text of a prompt with `{placeholders}`, filled in at run time. `ChatPromptTemplate.from_messages([("system", ...), ("human", ...)])` makes one; invoking it with a dict returns the messages. *C#:* a parameterized SQL command. (Lesson 3.1)

**`@property`**: a decorator that turns a method into something you read like a field, such as `unit.is_legacy`. *C#:* a get-only property. (Lesson 1.2)

**`Protocol`**: a class that describes the methods a type must have. Any class with matching methods fits, without inheriting from it. *C#:* an interface, but satisfied structurally; checked by tools, not at run time. (Pre-work 04)

**provenance**: where a piece of data came from and how it was made. Each chunk records its `doc_id`, `version`, `section`, content hash and embedding model, so a search result can be cited and checked. (Lesson 2.4)

**`provider` (response field)**: who really answered a `/diagnose` request: `recorded` (a replayed Gemini answer), `gemini` (a live call) or `fake`. A recording miss says `"fake"` plus the warning `recording-miss: answered by fake model`. (Lesson 3.3)

**psycopg (psycopg 3)**: the Postgres driver for Python. Parameters are written `%(name)s`. With `pgvector`'s `register_vector`, it accepts numpy arrays as vectors. *C#:* Npgsql. (Lesson 2.5)

**Pydantic model**: a class that extends Pydantic's `BaseModel`. It checks and converts incoming data against its type hints and raises clear errors for bad fields. FastAPI uses these for request and response bodies. *C#:* a DTO with data-annotation validation and `System.Text.Json` settings rolled into one. (Lesson 1.4)

**pydantic-settings / `Settings`**: a Pydantic model that loads configuration from environment variables and a `.env` file. Ours reads every `FIELDASSIST_*` variable. *C#:* `IOptions<T>` bound from `appsettings.json` and environment variables. (Lesson 1.5)

**PyPI**: the Python Package Index at pypi.org, where packages like `fastapi` are published. *C#:* nuget.org. (Pre-work 01)

**`pyproject.toml`**: the project file. It lists the project name, Python version, dependencies and tool settings. *C#:* the `.csproj` file. (Pre-work 01)

**pytest**: the test runner we use. Tests are plain `test_*` functions with `assert`. *C#:* xUnit plus `dotnet test`. (Pre-work 06)

## Q

**quality gate**: a check in CI that must pass before a change can merge. Every job in our pipeline is one; the eval gate adds one for answer quality (`make eval` exits 1 below its thresholds). *C#:* a coverage threshold, or a required check on a pull request. (Lesson 3.5; Day 5, Part 6)

**quarantine**: keeping a suspicious chunk out of the prompt while logging it. `screen_documents` quarantines any chunk where `flag_injection` finds a pattern, with the warning `quarantined: <chunk id> looks like a prompt injection`. (Lesson 3.4)

**query cache (shipped)**: `data/embeddings/query-cache.jsonl`, Gemini vectors for 60 queries (the 20 golden questions, 34 common ones and 6 Day 4 voice transcripts and paraphrases). Matching ignores case and extra spaces, so offline search costs nothing. (Lesson 2.4)

## R

**RAG (retrieval-augmented generation)**: first retrieve the chunks that match the question, then let the model generate an answer from them only. Our chain: shape the query, retrieve, screen, format the context, prompt, structured answer, guardrails. (Lessons 3.2 and 3.3)

**recording / replay**: storing a real model answer once and returning it later instead of calling the model. Our recordings live in `data/recordings/rag/`, keyed by the first 24 hex characters of `sha256(model id + rendered prompt)`. `recorded` mode (the default) replays them for free; a miss falls back to the fake. Only the trainer runs `make record`. *C#:* a WireMock or VCR cassette, keyed by prompt instead of URL. (Lessons 3.3 and 3.5)

**redaction**: replacing secrets and personal data in text with placeholders such as `[EMAIL]`, `[PHONE]` or `password: [SECRET]`, before the text is embedded. We count what we redact on every `make index` run. (Lesson 2.2, Lab 2.1)

**re-indexing (incremental)**: bringing the index up to date by comparing content hashes and embedding only what changed: insert new chunks, update changed ones, delete removed ones (`plan_reindex`). A second `make index` run does nothing. (Lesson 2.4, Lab 2.2)

**Redis**: an in-memory key-value store, used here only as a cache: losing it loses nothing. Redis 8 runs from `docker-compose.yml` (`make redis-up`). *C#:* the store behind `IDistributedCache` / StackExchange.Redis. (Lesson 4.4, Lab 4.3)

**Redis Query Engine**: the search and vector index built into Redis 8 (`FT.CREATE`, `FT.SEARCH`). The given `ensure_index` creates `fielddx-cache-idx` with five TAG fields and an HNSW, COSINE, 768-dimension vector field. Older Redis versions don't have it, and the cache then bypasses. (Lesson 4.4)

**REPL (read-eval-print loop)**: the interactive `>>>` prompt you get by running `python`. Type a line and see the result straight away. *C#:* C# Interactive or `dotnet fsi`. (Pre-work 01)

**resampling**: converting audio to another sample rate or channel layout. Lab 4.4 uses PyAV's `AudioResampler(format="s16", layout="mono", rate=16000)` to turn 48 kHz stereo browser audio into our 16 kHz mono PCM16. (Lesson 4.5, Lab 4.4)

**response model**: the model that shapes an endpoint's JSON output and its OpenAPI description. FastAPI takes it from the return type hint, such as `-> InspectionResponse`. (Lesson 1.4)

**respx**: a library that intercepts `httpx` calls in tests and returns canned responses, so tests never touch the network. (Lesson 1.6)

**retriever**: a Runnable that takes a query and returns `Document`s. Ours, `KnowledgeRetriever`, extends LangChain's `BaseRetriever` and wraps Day 2's hybrid search, because `PGVectorStore` maps only one vector column. (Lesson 3.3)

**retry (safe retry)**: trying a failed call again. We retry only on errors that might be temporary (502, 503, 504, timeouts, connection errors), and never on 4xx errors, which won't fix themselves. (Lesson 1.6)

**router (`APIRouter`)**: a group of related endpoints with a shared path prefix, added to the app with `include_router`. *C#:* a controller, or `MapGroup()` in minimal APIs. (Lesson 1.1)

**RRF (Reciprocal Rank Fusion)**: a way to merge ranked lists: each item scores 1 / (60 + rank) in every list it appears in, and the scores are added. It uses ranks, not raw scores, so lists on different scales can be merged. Hybrid scores are RRF values, about 0.016–0.033. (Lesson 2.5, Lab 2.3)

**RTP (Real-time Transport Protocol)**: the format WebRTC uses to send audio and video in small, numbered, timestamped packets over UDP, encrypted (SRTP). A late packet is dropped, not resent. (Lesson 4.5)

**ruff**: a fast linter and formatter for Python. `ruff check` finds problems, and `ruff format` fixes layout. *C#:* Roslyn analyzers plus `dotnet format`. (Tooling cheat sheet)

**Runnable**: anything you can put in an LCEL chain: a prompt, a model, a parser, a retriever, a function in `RunnableLambda`, or a whole chain. Every Runnable has `.invoke()`, `.batch()` and `.stream()`. `RunnablePassthrough.assign(key=...)` keeps the input dict and adds one key. *C#:* an `IRunnable<TIn, TOut>`-style interface. (Lessons 3.1 and 3.3)

**`RunnableLambda`**: wraps a plain Python function as a Runnable, so it can sit in an LCEL chain: `RunnableLambda(shape_query)`. LangChain also does this for you when a function meets `|` next to a Runnable (see **coercion**). *C#:* wrapping a `Func<TIn, TOut>` in an adapter. (Lessons 3.1 and 3.3)

**`RunnableParallel`**: a Runnable built from a dict of Runnables. It runs every value on the same input and returns a dict of the results, e.g. `{"request": RunnablePassthrough(), "query": RunnableLambda(shape_query)}`. A plain dict in a chain becomes one. (Lessons 3.1 and 3.3)

**runner (CI)**: the machine that runs a CI job. GitHub's `ubuntu-latest` runners come with Docker, so Testcontainers works there; Windows and macOS runners can't run Linux containers. *C#:* an Azure DevOps agent (`pool: vmImage`). (Day 5, Part 6)

**Ryuk**: a small helper container (`testcontainers/ryuk`) that Testcontainers starts next to your containers. It watches the test process and removes every container it started when the process ends, even after a crash or Ctrl+C. (Day 5: the given tests)

## S

**sample rate**: how many audio samples are taken per second. Our pipeline uses 16 kHz (16,000 per second); browsers record at 48 kHz, and Gemini TTS returns 24 kHz. A wrong rate in a header makes audio play too fast or too slow. (Lesson 4.3)

**`SCAN` / `UNLINK`**: the safe way to find and delete many Redis keys. `SCAN` (`scan_iter`) walks keys with a cursor, a few hundred at a time; `UNLINK` frees memory in the background. `KEYS` reads every key in one blocking call: never use it in production code. (Lesson 4.4, Lab 4.3)

**schema bloat**: copying every column of a wide legacy table into documents or metadata "just in case". It makes search noisier and leaks data. The fix is an allowlist of the columns that help. (Lesson 2.1)

**scope (fixture)**: how long a pytest fixture lives: `function` (the default: one per test), `class`, `module` (one per file) or `session` (one per test run). Expensive, read-only things get a wide scope; anything a test changes gets function scope. *C#:* `function` = the per-test constructor, `module` = `IClassFixture<T>`, `session` = `ICollectionFixture<T>`. (Day 5: the given tests)

**SDP (Session Description Protocol)**: the plain-text description a WebRTC peer sends in its offer or answer: the media (`m=audio`), codecs (Opus), encryption fingerprints and ICE candidates. Our endpoint takes the browser's offer and returns aiortc's answer. (Lesson 4.5, Lab 4.4)

**`self`**: the first parameter of every method, which refers to the object the method was called on. *C#:* `this`, but written out explicitly. (Pre-work 04)

**semantic cache**: a cache that also returns an answer for a question with the same *meaning* in other words, by comparing embeddings. Ours reuses an answer at cosine distance ≤ 0.12 (`cache_semantic_threshold`, measured on the shipped vectors), only inside the same tenant, index version, model, symptoms and vector space, and labels the hit with a `cache:` warning. (Lesson 4.4, Lab 4.3)

**semantic search**: search by meaning: embed the query, then find the chunks whose vectors are nearest. It finds "REF_LOSS" for "Reference LED off". The opposite is lexical (word) search. (Lessons 2.4 and 2.5)

**semaphore**: a counter that limits how many coroutines can run a block at once: `async with asyncio.Semaphore(5):`. *C#:* `SemaphoreSlim`. (Lesson 1.3)

**Server-Timing**: a standard response header for server-side timings. `/diagnose` sends `Server-Timing: app;dur=0.9`, the milliseconds spent in the endpoint: about 12 ms for a recorded miss, under 1 ms for a cache hit. (Lab 4.3)

**service container (CI)**: a container a CI job starts next to its steps, with a health check, such as the `pgvector` service of our eval-gate job, mapped to `localhost:5432`. It serves plain commands (`make index`, `make eval`); tests start their own with Testcontainers instead. *C#:* `resources: containers:` plus `services:` in Azure DevOps. (Day 5, Part 6: the pipeline)

**set**: a built-in collection of unique items with fast membership tests, `{"FAN_FAIL", "REF_LOSS"}`. *C#:* `HashSet<T>`. (Pre-work 03)

**signalling**: the WebRTC step where two peers exchange SDP offer and answer to agree how to talk. WebRTC doesn't say how; ours is a normal HTTP `POST /api/v1/webrtc/offer`. The media itself never goes through it. (Lesson 4.5)

**skip (pytest)**: a result that means "this test can't run here" (no Docker, no mock ACL, a missing optional package), via `@pytest.mark.skip` or `pytest.skip(...)`. It says nothing about the code. Under `FIELDASSIST_REQUIRE_DOCKER=1` our container tests fail instead of skipping. Compare **xfail**. *C#:* `[Fact(Skip = "...")]`. (Day 5: the given tests)

**slice**: a copy of part of a sequence, `items[start:stop]`, where `stop` is excluded. Negative numbers count from the end. *C#:* ranges, `items[1..4]`. (Pre-work 03)

**smoke test**: a quick test that the basics work at all. `tests/test_smoke.py` checks that the app imports, `/health/live` and `/docs` answer, and settings load. It passes in the fresh starter. (Lesson 1.1)

**snapshot test**: a test that keeps a reviewed copy of an output in git and fails when the output changes. Ours compares the live OpenAPI document with `contracts/openapi.snapshot.json`; `make snapshot` rewrites the file (the test then skips) and you review `git diff`. *C#:* "verify" or approval tests (a `.verified.json`). (Day 5: the given tests in `tests/test_contracts.py`)

**source conflict**: two sources that give different values for the same fact. The 2015 SLR 5500 service manual says the receiver sensitivity is 0.3 uV; the 2023 data sheet says 0.22 uV. Every `<source>` block carries its `published` date, and prompt rule 3 tells the model to follow the newer one and say the older one differs (golden g15). (Lesson 3.3)

**source version (cache)**: the knowledge index's version number (Day 2's `current_index_version()`), part of every cache key and search filter. `make index` bumps it when rows change, so answers built from old manuals become unreachable at once. (Lesson 4.4, Lab 4.3)

**spy**: a fake that also records how it was called, so a test can act first and check afterwards. `FakeAclClient.calls` is one: every request, idempotency key and correlation id the app sent. *C#:* what Moq's `Verify(...)` checks. (Day 1; Day 5: the given tests)

**SSE (server-sent events)**: a simple one-way stream of text events from server to client over a normal HTTP response. Good for streaming an answer; it can't carry audio up from the client. Compare WebSocket and WebRTC. (Lesson 1.7)

**stateless (service)**: a service that keeps no data between requests. Any copy of it can handle any request. Ours stores nothing; the ACL, PGVector and Redis hold the data. (Day 1 welcome)

**structural typing**: deciding whether a type fits by the methods it has, not by what it inherits from. Also called duck typing: "if it quacks like a duck…". (Pre-work 04)

**structured output**: asking the model to answer in a fixed JSON shape and parsing it into a Pydantic model. `llm.with_structured_output(DiagnosisAnswer, include_raw=True)` returns `{"raw", "parsed", "parsing_error"}`; an invalid reply gives `parsed=None` and a safe decline. *C#:* sending a JSON schema, then `JsonSerializer.Deserialize<T>()`. (Lesson 3.1, Lab 3.2)

**STT (speech-to-text)**: turning speech into text. We send a 16 kHz mono WAV to `gemini-3.5-flash-lite` with "Transcribe ... exactly". `transcribe` checks the format first, and the reply returns the transcript so the app can show what was heard: STT can be wrong ("TX-Lite" for "TX light"). (Lesson 4.3, Lab 4.2)

**STUN / TURN**: helper servers for WebRTC across real networks. STUN tells a peer its public address; TURN relays the media when no direct path works (often behind corporate firewalls). Our same-machine demo uses neither. (Lesson 4.5)

**Swagger UI**: the interactive API page FastAPI serves at `/docs`, built from the OpenAPI document. You can send test requests from it. *C#:* the same Swagger UI you get from Swashbuckle. (Lesson 1.4)

## T

**TAG field (Redis)**: an exact-value field in a Redis search index, filtered with `@tenant:{acme}`. Special characters must be escaped (`RX\-200`; the given `escape_tag` does it). The semantic cache's KNN search runs inside a TAG filter. (Lesson 4.4)

**task (`asyncio.Task`)**: a coroutine that has been scheduled on the event loop with `asyncio.create_task(...)`. It runs whenever the loop gets a chance, even if nobody awaits it yet. *C#:* a running `Task`. (Async cheat sheet)

**task type (embeddings)**: a hint that tells Gemini what a text is for: `RETRIEVAL_DOCUMENT` for chunks we index, `RETRIEVAL_QUERY` for search queries. Questions and passages are written differently, so they're embedded differently. (Lesson 2.4)

**`TaskGroup`**: `async with asyncio.TaskGroup() as tg:` runs several tasks and waits for all of them. If one fails, it cancels the rest. (Async cheat sheet)

**tenacity**: the retry library we use in the ACL client: attempts, exponential backoff with jitter, and which errors to retry. *C#:* Polly. (Lesson 1.6)

**tenant / tenant isolation**: a tenant is one customer (or fleet) of a shared service; isolation means one tenant can never see another's data. The `X-Tenant-ID` header names the tenant (`default` if missing; invalid values such as `acme:*` get a 422), and it's in every cache key and search filter. (Lesson 4.4, Lab 4.3)

**`TestClient`**: FastAPI's test client. It calls the app in memory, with no server and no network. *C#:* the `HttpClient` you get from `WebApplicationFactory.CreateClient()`. (Lesson 1.4, Pre-work 06)

**Testcontainers**: a library that starts real services (here `pgvector/pgvector:pg17` and `redis:8.2`) in Docker from test code, gives you their address, and removes them afterward, with **Ryuk** as a safety net. Our session fixtures (`pgvector_url` and `redis_url`) start one container per test run and skip cleanly without Docker. *C#:* the same idea as Testcontainers for .NET. (Lesson 2.6, Lab 2.4; Day 5: `make test-all`)

**thread pool**: a set of reusable worker threads. .NET runs async continuations on its thread pool. In Python, `asyncio.to_thread` sends blocking work to one so the event loop stays free. (Lesson 1.3)

**timeout**: the longest you'll wait for something before giving up. We set one on every ACL call (`acl_timeout_seconds`), and `asyncio.timeout()` limits any group of awaits. *C#:* `HttpClient.Timeout` or a `CancellationTokenSource` with a delay. (Lesson 1.3, Lesson 1.6)

**`tmp_path`**: a built-in pytest fixture that gives each test a fresh, empty folder (a `pathlib.Path`), cleaned up by pytest. *C#:* a temp folder made in the constructor and deleted in `Dispose`. (Day 5: the given tests)

**token**: the unit a model reads and writes, a word or part of a word (about 4 characters of English). Costs and limits are per token. A `/diagnose` request uses about 2160 (about 1944 in, 218 out), estimated at about $0.000282 with placeholder prices. (Lesson 3.5)

**token budget (`max_output_tokens`)**: the most tokens a model may write in one answer, thinking included. Ours is 512. g03 and g10 hit it, their JSON is cut off, and they decline with `model-output-invalid`. (Lesson 3.5)

**`to_thread`**: `await asyncio.to_thread(func, arg)` runs a blocking function in a worker thread and awaits its result. *C#:* `await Task.Run(() => Func(arg))`. (Lesson 1.3)

**TODO marker**: a `TODO(labN)` comment in the starter code that marks what you write in Lab N. Unfinished ones raise `NotImplementedError("TODO(labN): …")`. (Lesson 1.1)

**TODO reporter**: our pytest add-on in `tests/conftest.py`. It shows unfinished labs as one-line `NOT DONE YET` messages instead of tracebacks and prints a per-lab progress table. (Lesson 1.1)

**TTL (time to live)**: how long a key may live before Redis deletes it by itself. Both keys of a cache entry get `cache_ttl_seconds` (3600 s), so a stale answer can't live forever. *C#:* `AbsoluteExpirationRelativeToNow`. (Lesson 4.4, Lab 4.3)

**TTS (text-to-speech)**: turning text into speech. Ours is `gemini-3.8-flash-lite-tts` (API version `v1beta`, voice `Kore`, 24 kHz PCM16). We speak only the summary, at most 40 words, and cache each spoken sentence by text. In recorded mode, a sentence without a recording plays a short tone. (Lesson 4.3, Lab 4.2)

**tuple**: a fixed-size, immutable sequence, `(4, 2, 1)`. Tuples compare item by item, which makes them good for version numbers. *C#:* `ValueTuple`. (Pre-work 03)

**type hint**: an annotation that says what type a variable, parameter or return value should be: `def f(site_id: str) -> str | None:`. Python doesn't enforce hints at run time; tools and Pydantic use them. (Pre-work 02, Pre-work 04)

## U

**UDP**: a network protocol that sends packets without delivery guarantees or ordering. Bad for files, good for live audio: a late packet is skipped instead of holding everything up, as it would on TCP. WebRTC media runs on UDP. (Lesson 4.5)

**unpacking**: assigning the items of a sequence to several names at once: `major, minor, patch = (4, 2, 1)`. `*rest` collects the leftovers. *C#:* deconstruction. (Pre-work 03)

**unsupported claim**: a step whose words mostly don't appear in the chunks it cites. `check_unsupported_claims` drops a step with less than 50% word overlap, with the warning `unsupported-claim: step N shares only X% of its words with its sources`. (Lesson 3.4, Lab 3.3)

**upsert**: insert a row, or update it if its key already exists. In Postgres: `INSERT ... ON CONFLICT (chunk_id) DO UPDATE SET ...`. It makes `make index` safe to run again. *C#:* EF Core's `ExecuteUpdate` plus insert, or a SQL `MERGE`. (Lab 2.3)

**UUID (`uuid4` / `uuid5`)**: a 128-bit unique ID. `uuid4()` is random. `uuid5(namespace, key)` always gives the same ID for the same key, which we use to turn an idempotency key into a stable `inspectionId`. *C#:* `Guid.NewGuid()`; .NET has no built-in name-based version 5. (Lesson 1.6, Lab 1.3)

**uv**: the tool that installs Python versions, manages packages and virtual environments, and runs commands in a project (`uv sync`, `uv add`, `uv run`). *C#:* the `dotnet` CLI plus NuGet. (Pre-work 01)

**uvicorn**: the ASGI server that runs our FastAPI app. `make run` starts it through `fastapi dev`. *C#:* Kestrel. (Lesson 1.1, Tooling cheat sheet)

## V

**vacuous test**: a test that passes whatever the code does, for example `assert cited <= retrieved` when `cited` is empty, or "Redis is empty" when the keys had expired anyway. Find one with a **mutation check**. (Day 5: the given tests)

**validator (Pydantic)**: a method on a Pydantic model, marked `@field_validator` or `@model_validator`, that checks or cleans a value beyond its type. For example, it strips symptoms or rejects an `observedAt` in the future. *C#:* a custom `ValidationAttribute` or `IValidatableObject`. (Lesson 1.4)

**vector**: an ordered list of numbers, such as the 768 floats of an embedding. In pgvector it's a column type, `vector(768)`; in Python it's a numpy array. (Lessons 2.4 and 2.5)

**virtual environment (`.venv/`)**: a folder with one project's Python interpreter link and installed packages, kept apart from other projects. Rebuild it with `uv sync`; never commit it. *C#:* no direct match; think of it as the resolved packages your app runs with, like the contents of `bin/`. (Pre-work 01)

**vision model**: a language model that also reads images. We use `gemini-3.5-flash-lite` (the setting `vision_model`) to check rack wiring, with a rule-based prompt, a JSON schema (`RackCheckAnswer`) and our own checks on the reply. Images are billed by pixels, so we downscale to 1024 px first. (Lessons 4.1 and 4.2, Lab 4.1)

## W

**WAV header**: the 44 bytes in front of the samples in a WAV file (starting `RIFF` ... `WAVE`) that say the sample rate, channels and sample width. `pcm_to_wav` adds one with Python's `wave` module; `wav_info` reads it back. *C#:* NAudio's `WaveFileWriter`. (Lesson 4.3, Lab 4.2)

**WebRTC**: a browser technology for real-time, two-way audio, video and data between two peers. It splits the job into **signalling** (exchanging SDP offer and answer, here over `POST /api/v1/webrtc/offer`) and **media** (RTP packets over UDP, with ICE to find a path and jitter buffers for uneven networks). Better than a WebSocket for live talk on lossy links, and much harder to set up. *C#:* SIPSorcery. (Lessons 1.7 and 4.5, optional Lab 4.4)

**WebSocket**: a long-lived, two-way connection over one TCP socket, started with an HTTP upgrade. We use one to stream audio chunks from the technician and send acknowledgments back. *C#:* ASP.NET Core WebSockets or, at a higher level, SignalR. (Lesson 1.7)

**wiring spec**: an approved table of what each port must have, one row per port, "cable" or "nothing" (`data/wiring/slr5500-wiring.md`). Day 5 looks a rule up by model and port, then compares it with what the vision model saw, in plain Python. A lookup finds the rule or says there is none; unlike a vector search, it never returns "the closest" one. (Day 5)

**`with` statement**: runs a block inside a context manager, so cleanup always happens: `with open(path) as f:`. `async with` is the async version. *C#:* `using` and `await using`. (Pre-work 05)

**work order**: the record the C# ACL creates for each inspection, with an ID like `WO-000123`. The ACL owns it; our service only asks for it. (Lesson 1.6)

**workflow (GitHub Actions)**: one YAML file in `.github/workflows/` at the **root** of a repository, with triggers (`on:`) and jobs. Ours is `ci.yml`; `make ci-local` runs its jobs' commands on your machine as a dry run. *C#:* an Azure DevOps pipeline file. (Day 5, Part 6: the pipeline)

## X

**xfail (pytest)**: a result that means "this test runs, and we expect it to fail because of a known bug": `@pytest.mark.xfail(strict=True, raises=AssertionError, reason="...")`. `raises=` limits the expected failure to that exception, so a crash isn't hidden as the known bug. It documents the bug and keeps it visible (`[1 known bug (xfail)]` in our progress table). With `strict=True`, a test that unexpectedly passes (**XPASS**) fails the run, so a fixed bug gets noticed. Ours: rack-02's BNC coax on REF, which the recorded port model calls "N-type" (Day 5: the given tests). *C#:* no direct match; the closest is a test asserting the current wrong behavior with a `// BUG` comment. (Day 5: the given tests)
