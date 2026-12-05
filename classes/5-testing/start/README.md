# Class 5: Python QA and integration testing (PyTest, Testcontainers, CI, end to end)

The whole **Field Diagnosis Assistant** from Classes 1–4 (intake, knowledge index, cited
RAG answers, vision, voice and the Redis cache), complete and working. Today you don't
write app code: you write the **tests** that keep it stable before the C# ACL bridge
depends on it, a **CI pipeline** that runs them, and you run the whole assistant end to end.

```bash
make setup                    # install Python packages into .venv (uses uv)
make check                    # every test that runs without Docker, plus container tests (skipped without Docker)
make lab N=2                  # run only Lab 5.2's tests
make test-all                 # EVERYTHING, Docker required: container tests fail instead of skipping
make snapshot                 # accept an API change on purpose: rewrite contracts/openapi.snapshot.json
make ci-local                 # dry-run .github/workflows/ci.yml here, job by job (JOBS="lint unit")
make e2e-up                   # start the mock C# ACL, pgvector, Redis and this API in Docker
make e2e-demo                 # the end-to-end scenario, as a ✔/✘ checklist
make e2e-down                 # stop it all and delete its data
make help                     # every other command
```

## The labs (search the code for `TODO(lab5.`)

| Lab | You write | Files |
|---|---|---|
| 5.1 | a parametrized priority table, a ProblemDetails test, an endpoint test with a recording fake ACL, a respx retry test, and the `api_client` factory fixture | `tests/test_lab5_1_unit_api.py`, `tests/conftest.py` |
| 5.2 | the OpenAPI snapshot test, "invalid payloads never reach the ACL", the `pgvector_container` and `redis_container` session fixtures, retrieval and cache tests against the real containers | `tests/test_lab5_2_contracts.py`, `tests/test_lab5_2_containers.py`, `tests/containers.py` |
| 5.3 | AI behavior tests: citations ⊂ retrieved, declines the 4 must-decline questions, the injected chunk is quarantined, a paraphrase skips the LLM, the blurry photo is `cannot_tell` | `tests/test_lab5_3_ai_behaviour.py` |
| 5.4 | the CI jobs `lint` → `unit` → `integration` → `eval-gate` (`tests/test_lab5_4_ci.py` checks them) | `.github/workflows/ci.yml` |

Given: all the app code, the earlier classes' tests (they pass from the start), the
per-test fixtures `knowledge_db` and `cache_redis` (in `tests/containers.py`), the
snapshot helpers, `scripts/ci_local.py`, `compose.e2e.yml`, `scripts/e2e_demo.py`, and
`ci/azure-pipelines.yml`: the same pipeline in Azure DevOps YAML, to compare line by line.

## Test markers (pytest `-m`)

| Marker | Needs | In CI job |
|---|---|---|
| `db` | Docker (a Testcontainers pgvector) | integration |
| `redis` | Docker (a Testcontainers Redis 8) | integration |
| `eval` | Docker: the golden-set gate | integration (and `make eval` in eval-gate) |
| `integration` | the mock C# ACL on localhost:8080 (`make acl-up`); skipped otherwise | – |
| `webrtc` | `uv sync --group webrtc`; not in `make check` | – |
| everything else | nothing | unit |

## The end-to-end run

`make e2e-up` builds this folder's Dockerfile and starts four containers from
`compose.e2e.yml`: `mock-acl`, `pgvector`, `redis` and `api` (which loads the shipped index
on start). Only the API is published, on <http://localhost:8000> (port busy?
`make e2e-up e2e-demo E2E_PORT=8001`). `make e2e-demo` then plays one technician's
visit: an inspection registered with the C# ACL, a rack photo, a voice question with a
cited and spoken answer, a declined out-of-scope question, and the repeat served from
the cache. `make e2e-down` removes everything, data included.

**Nothing costs money.** Tests, CI and the end-to-end run use
`FIELDASSIST_LLM_PROVIDER=recorded`: real Gemini answers, replayed from `data/recordings/`.

**Docker in the Dev Container.** Testcontainers uses the host's Docker through the
mounted socket, and it works out the container address itself, so `make check` runs the
container tests there too. The CI runner (`ubuntu-latest`) has Docker built in.
