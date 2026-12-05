# Lesson 5.6: CI quality gates: a pipeline in stages

> **In this lesson** you'll read a GitHub Actions workflow the way you read an Azure DevOps pipeline: jobs in stages, `needs`, runners, caching, service containers, and Testcontainers on a CI runner.
> **Time:** 10 min read + 5 min try-it · **You need:** Lessons 5.1–5.5

## Why this matters

All of today's tests are only useful if they run on **every** change, before it's merged, on a machine nobody configured by hand. A **CI** (continuous integration) pipeline does that. It also stops a bad change at the cheapest point: a lint error should fail in seconds, not after the slow container tests. And it must never call Gemini or need a secret, because then every pull request would cost money and could leak a key.

## The idea

### Four stages, cheapest first

```text
lint ──▶ unit ──▶ integration ──▶ eval-gate
ruff     no Docker  Testcontainers   real pgvector service,
                    (db or redis)    make index, make eval
```

| Job | Runs | Needs Docker? | Fails when |
| --- | --- | --- | --- |
| `lint` | `make lint` (ruff check + format check) | no | style or a lint rule breaks |
| `unit` | `uv run pytest -m "not db and not redis and not eval"` | no | any unit, API or contract test fails |
| `integration` | `uv run pytest -m "db or redis"` with `FIELDASSIST_REQUIRE_DOCKER: "1"` | yes | a container test fails, **or can't run** |
| `eval-gate` | `make index`, then `make eval` against a pgvector service | yes | a golden-set score drops below its threshold |

A **job** is a set of steps that runs on one fresh machine, a **runner**. **`needs: lint`** makes `unit` wait for `lint` and skip if it failed. That's the order, and it saves runner minutes: no container starts for a commit that doesn't even lint. A **quality gate** is a check that blocks the merge. Here every job is one, and `eval-gate` adds one for answer quality (Class 3's thresholds).

### What every job starts with

A runner starts empty, so every job repeats three steps:

```yaml
    steps:
      - uses: actions/checkout@v4          # get the code
      - uses: astral-sh/setup-uv@v6        # install uv (with: version, enable-cache)
        with:
          version: "0.13.10"
          enable-cache: true
      - run: uv sync --locked              # install exactly what uv.lock says
```

`uses:` runs a published **action**: a reusable step, like a marketplace task in Azure DevOps. `run:` runs a shell command. `uv sync --locked` fails if `uv.lock` is out of date with `pyproject.toml`, so CI never quietly installs different versions from your laptop. `enable-cache: true` keeps uv's download cache between runs, keyed by the lock file, so a warm install takes seconds.

### Service containers versus Testcontainers

The pipeline uses Docker in two different ways:

- **integration** uses **Testcontainers**, the same fixtures as on your laptop. GitHub's `ubuntu-latest` runners have Docker built in, so nothing extra is needed. Windows and macOS runners can't run Linux containers, so this job stays on Ubuntu.
- **eval-gate** uses a **service container**: the workflow starts `pgvector/pgvector:pg17` next to the job, waits for its health check (`pg_isready`), and maps it to `localhost:5432`. `make index` and `make eval` are normal commands that expect a running database, like `make db-up` in class. Testcontainers is for tests; a service container is for commands.

### Settings that keep CI safe and cheap

```yaml
env:
  FIELDASSIST_LLM_PROVIDER: recorded   # replay real Gemini answers: free, deterministic
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true             # a new push cancels the old run on that branch
permissions:
  contents: read                       # the jobs can read the repo, nothing more
```

There is no `GOOGLE_API_KEY` anywhere in the file, and the Lab 5.4 checker fails if one appears.

### GitHub Actions ↔ Azure DevOps

`ci/azure-pipelines.yml` (given) is the same pipeline in Azure DevOps YAML:

| GitHub Actions | Azure DevOps |
| --- | --- |
| workflow file in `.github/workflows/` | pipeline file (`azure-pipelines.yml`) |
| `on: push` / `pull_request` | `trigger:` / `pr:` |
| `jobs.<name>` | `stages:` → `jobs:` (one stage per job here) |
| `needs: lint` | `dependsOn: Lint` |
| `runs-on: ubuntu-latest` | `pool: vmImage: ubuntu-latest` |
| `uses: actions/checkout@v4` | `- checkout: self` |
| `uses: astral-sh/setup-uv@v6` | a `script:` that installs uv (no official task) |
| `run:` | `script:` |
| `env:` | `variables:` |
| `services:` on the job | `resources: containers:` + `services:` on the job |
| `defaults: run: working-directory:` | `workingDirectory:` on each step |

Two real differences show up in the file. An Azure agent waits for a service container only if the container has a health check, and the pgvector image has none: the file adds one under `options:` (the same flags as GitHub) plus a "Wait for pgvector" step, to be safe. And uv is installed with a script, not a task. The Azure file hasn't been run on a real Azure DevOps agent. It shows the mapping, line by line.

### Where the workflow must live

GitHub only reads workflows from `.github/workflows/` at the **root** of a repository. Our project lives in `classes/5-testing/start/` of the course repo, so the file sets `defaults: run: working-directory: classes/5-testing/start`. To use it for real, copy it to the repo root's `.github/workflows/` and keep that working directory. In the starter it stays in the project, where the Lab 5.4 checker reads it.

### Check it before you push: `make ci-local`

A typo in `needs:` only shows up after a push, minutes later. Two local checks catch it first:

- `tests/test_lab5_4_ci.py` (given) parses the YAML in a fraction of a second: the four job names, the `needs` order, Ubuntu, checkout, setup-uv, `uv sync --locked`, the marker expressions, `FIELDASSIST_REQUIRE_DOCKER`, the pgvector service, and no Gemini.
- `make ci-local` is a **dry run**. It runs each job's `run:` steps in `needs` order on your machine, skips the `uses:` actions, and starts the job's `services:` with `docker run` on a free port.

How far that's verified: the course's `ci.yml` is clean under `actionlint` (a workflow linter), and every job's commands pass locally with `make ci-local`. It has **not** been run on GitHub's own runners in this course. A green dry run proves the commands are right; it can't prove anything about GitHub's machines, caches or network.

> **Coming from C#:** This is an Azure DevOps YAML pipeline with four stages: `dotnet format --verify-no-changes`, `dotnet test --filter Category!=Integration`, `dotnet test --filter Category=Integration` with Testcontainers for .NET, and a quality gate. `needs` is `dependsOn`, `runs-on` is `pool`, and `uses:` is a task.
> **Where it breaks:** Each GitHub job is a **fresh** machine, so nothing carries over between jobs unless you upload it as an artifact or restore a cache. That's why all four jobs check out and run `uv sync`. And a GitHub workflow can only live at the repo root, while an Azure pipeline file can sit anywhere you point the pipeline at.

## See it

The end of a real `make ci-local` run with the finished workflow (the full output is in Lab 5.4):

```text
▶ job lint  (Lint (ruff))
    skip  uses: actions/checkout@v4 (a GitHub action; not needed locally)
    skip  uses: astral-sh/setup-uv@v6 (a GitHub action; not needed locally)
    run   uv sync --locked
    run   make lint
...
▶ job eval-gate  (Eval gate (golden set, recorded answers))
    service pgvector: healthy
...
✔ All scores meet the gate.

Local CI run (26 s):
  ✔ lint
  ✔ unit
  ✔ integration
  ✔ eval-gate
```

## Try it

1. Open `.github/workflows/ci.yml` and `ci/azure-pipelines.yml` side by side. Find the `needs:` / `dependsOn:` pairs and the pgvector service in both.
2. The unit job runs `-m "not db and not redis and not eval"`. Why `not eval` too? (The eval-gate test needs a database: it's marked `eval` **and** `db`. `not db` alone would already leave it out, but `not eval` says what you mean and survives a marker change.)
3. Why set `FIELDASSIST_REQUIRE_DOCKER: "1"` on the integration job? What would a run look like without it, on a runner where Docker failed to start? (Every container test would skip, and the job would go green having tested nothing.)

## Watch out

- **Slow jobs first.** Putting `integration` before `lint` wastes minutes on commits that don't even lint. Cheapest first.
- **A marker expression that's too wide.** `-m "not db"` in the unit job still includes the Redis tests, which then need Docker. List all three.
- **`uv sync` without `--locked`.** CI may resolve different versions from your laptop. `--locked` fails instead.
- **Putting a key in the workflow "just for the eval".** The eval replays recordings. If something needs a key, it doesn't belong in CI.

## Recap

- Four jobs, cheapest first: lint → unit → integration → eval-gate, chained with `needs`.
- Every job starts empty: checkout, setup-uv (with cache), `uv sync --locked`.
- Integration uses Testcontainers on the runner's Docker; the eval gate uses a service container.
- Recorded answers, no keys, read-only permissions, cancel stale runs.
- The test checker and `make ci-local` catch mistakes before a push; GitHub's runners themselves aren't tested here.

**Next:** [Lab 5.4: CI workflow](../labs/lab-5-4-ci-pipeline/README.md), then the [end-to-end capstone](../labs/capstone/README.md)
