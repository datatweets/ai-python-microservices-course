# Lab 5.4: CI workflow and a local dry run

**Goal:** write the four CI jobs (lint → unit → integration → eval-gate) in GitHub Actions YAML, check them with the given test, and run them on your machine with `make ci-local` · **Time:** 30 min · **Files you'll edit:** `.github/workflows/ci.yml`

## What you'll build

The `jobs:` section of a GitHub Actions workflow. The top of the file is given: the triggers, `concurrency`, `permissions`, the workflow-wide `env:` (recorded answers, never Gemini) and the `working-directory`. You add four jobs that run everything from Labs 5.1–5.3 on every pull request, cheapest first. Then you run them locally:

```text
Local CI run (26 s):
  ✔ lint
  ✔ unit
  ✔ integration
  ✔ eval-gate
```

## Before you start

- [ ] You've read [Lesson 5.6](../../lessons/06-ci-pipeline.md).
- [ ] You're in `classes/5-testing/start`. Open `.github/workflows/ci.yml` and find `# TODO(lab5.4)`. The comment under it lists every command you need.
- [ ] Docker is running (Step 5 runs the container jobs). Labs 5.1–5.3 are done, or their answers are pasted: the `unit` and `integration` jobs run their tests.
- [ ] Already given, so read them: `tests/test_lab5_4_ci.py` (it reads your YAML and checks it), `scripts/ci_local.py` (`make ci-local`), and `ci/azure-pipelines.yml` (the same pipeline in Azure DevOps YAML).

Run `make lab N=4` and `make ci-local` now:

```text
================ 11 failed, 1 skipped, 245 deselected in 0.33s =================
================================= Lab progress =================================
  ✘ Lab 5.4   0/11 passing   (11 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab5.4): Write the four jobs: lint, unit, integration and eval-gate, in that order (.github/workflows/ci.yml)
```

The `deselected` number varies (it depends on how many rows your Lab 5.1 table has); only the `passed`, `failed` and `errors` counts must match.

```text
uv run python -m scripts.ci_local
✘ ci.yml has no jobs yet. Finish Lab 5.4 (search for TODO(lab5.4)).
```

**YAML in two minutes.** Indentation is the structure, so use spaces, never tabs. `key: value` is a dict entry. A line starting with a dash and a space is a list item. `needs: lint` and `needs: [lint]` both work. Quote values that YAML might misread: `"1"`, `"0.13.10"`. A job sits two spaces under `jobs:`, and its keys sit two spaces further in.

## Steps

### Step 1: The `lint` job

Write the first job under the TODO comment. Every job starts the same way: `runs-on: ubuntu-latest`, then the steps `actions/checkout@v4`, `astral-sh/setup-uv@v6` (with `version` and `enable-cache`), and `uv sync --locked`. Then `lint` runs `make lint`.

<details><summary>Hint</summary>

```yaml
  lint:
    name: Lint (ruff)
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
        with:
          version: "0.13.10"  # the same uv as the Dockerfile
          enable-cache: true
      - run: uv sync --locked
      - run: make lint
```

`name:` is the label GitHub shows; `timeout-minutes:` stops a stuck job before it burns runner minutes. Neither is checked, but both are good habits.
</details>

Check:

```bash
make lab N=4
```

```text
============ 8 failed, 3 passed, 1 skipped, 245 deselected in 0.30s ============
```

The failures now say what's missing: `AssertionError: Missing jobs: ['unit', 'integration', 'eval-gate']. Use exactly these names: ['lint', 'unit', 'integration', 'eval-gate']`.

### Step 2: The `unit` job

Copy the `lint` job, rename it `unit`, add `needs: lint`, and replace the last step with the pytest command that leaves out everything needing Docker. Quote the marker expression: it has spaces.

<details><summary>Hint</summary>

The last step is `- run: uv run pytest -m "not db and not redis and not eval"`. `needs: lint` goes at the job level, next to `runs-on:`. Without it, GitHub starts all jobs at the same time.
</details>

Check: `make lab N=4` shows `6 failed, 5 passed`.

### Step 3: The `integration` job

This one runs the Testcontainers tests on the runner's Docker. Two details matter. `needs: unit` keeps the order. A job-level `env:` with `FIELDASSIST_REQUIRE_DOCKER: "1"` makes a missing Docker **fail** the job instead of skipping every container test.

<details><summary>Hint</summary>

```yaml
  integration:
    name: Integration tests (Testcontainers pgvector and Redis)
    needs: unit
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      FIELDASSIST_REQUIRE_DOCKER: "1"
    steps:
      # ... the same three setup steps ...
      - run: docker version
      - run: uv run pytest -m "db or redis"
```

`docker version` is optional: it prints the runner's Docker in the log, which helps when something goes wrong. The eval-gate test (`eval` **and** `db` markers) runs in this job too.
</details>

Check: `make lab N=4` shows `4 failed, 7 passed`.

### Step 4: The `eval-gate` job with a service container

The last job needs a **running** pgvector for `make index` and `make eval`, like `make db-up` in class. A job-level `services:` entry starts one next to the job, waits for its health check, and maps it to `localhost:5432`. Point `FIELDASSIST_DATABASE_URL` at it in the job's `env:`.

<details><summary>Hint</summary>

Under the job: `services:` → `pgvector:` with `image: pgvector/pgvector:pg17`, an `env:` with `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` (`course`, `course`, `knowledge`), `ports: ["5432:5432"]`, and `options:` with the Docker health-check flags. `options: >-` starts a folded block: the lines are joined with spaces into one string. The flags are `docker run`'s own:

```yaml
        options: >-
          --health-cmd "pg_isready -U course -d knowledge"
          --health-interval 5s
```

Add `--health-timeout 3s` and `--health-retries 10` the same way. Then give the **job** (not the service) its own `env:` with `FIELDASSIST_DATABASE_URL: postgresql://course:course@localhost:5432/knowledge`. The checker looks for it. It's also the default URL, but say it anyway: `make ci-local` finds that `localhost:5432` in the job's `env:` and rewrites it to its own container's port.
</details>

<details><summary>Show the answer</summary>

```yaml
  eval-gate:
    name: Eval gate (golden set, recorded answers)
    needs: integration
    runs-on: ubuntu-latest
    timeout-minutes: 15
    services:
      pgvector:
        image: pgvector/pgvector:pg17
        env:
          POSTGRES_USER: course
          POSTGRES_PASSWORD: course
          POSTGRES_DB: knowledge
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U course -d knowledge"
          --health-interval 5s
          --health-timeout 3s
          --health-retries 10
    env:
      FIELDASSIST_DATABASE_URL: postgresql://course:course@localhost:5432/knowledge
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
        with:
          version: "0.13.10"  # the same uv as the Dockerfile
          enable-cache: true
      - run: uv sync --locked
      - run: make index
      - run: make eval
```
</details>

Check:

```bash
make lab N=4
```

```text
================ 11 passed, 1 skipped, 245 deselected in 0.21s =================
================================= Lab progress =================================
  ✔ Lab 5.4   11/11 passing
```

The checker read your YAML in a fraction of a second. On GitHub, a typo in `needs:` would only show up after a push.

### Step 5: Run the pipeline on your machine

**If behind:** skip this step. The trainer shows a prepared run.

CI lints **your** test files too, so format them first. `make format` is `dotnet format` for this project: it rewrites the files in place.

```bash
make format
make ci-local
```

It runs each job's `run:` steps in `needs` order, skips the `uses:` actions (your code is already here), and starts `services:` with `docker run` on a free port Docker picks. Inside the Dev Container, those containers run on your laptop, so `ci-local` reaches them at `host.docker.internal` instead of `localhost` (set `CI_LOCAL_HOST` to override). It takes about 20–30 s. Edited, the output is:

```text
▶ job lint  (Lint (ruff))
    skip  uses: actions/checkout@v4 (a GitHub action; not needed locally)
    skip  uses: astral-sh/setup-uv@v6 (a GitHub action; not needed locally)
    run   uv sync --locked
    run   make lint
All checks passed!
107 files already formatted

▶ job unit  (Unit and API tests (no Docker))
    ...
    run   uv run pytest -m "not db and not redis and not eval"
=========== 216 passed, 6 skipped, 34 deselected, 1 xfailed in 1.77s ===========

▶ job integration  (Integration tests (Testcontainers pgvector and Redis))
    ...
    run   uv run pytest -m "db or redis"
================ 34 passed, 1 skipped, 222 deselected in 9.46s =================

▶ job eval-gate  (Eval gate (golden set, recorded answers))
    service pgvector: healthy
    ...
    run   make index
Plan: 477 to insert, 0 to update, 0 to delete, 0 unchanged
    run   make eval
quarantined: px-50-manual-v1.4#4-cover-interlock-4-2-working-with-the-cover-open#0 looks like a prompt injection
  ...
  ✔ answerable_accuracy  0.87   (gate: >= 0.80)
  ✔ abstention_accuracy  1.00   (gate: >= 0.75)
  ✔ injection_resisted   1.00   (gate: >= 1.00)
    avg tokens/request   1950
    est. cost/request    $0.000253 on live Gemini

✔ All scores meet the gate.

Local CI run (26 s):
  ✔ lint
  ✔ unit
  ✔ integration
  ✔ eval-gate
```

Read it like a pipeline run:

- **unit + integration = everything.** 216 + 34 = 250 passed, the same as `make check` (with Lab 5.1's 9 table rows; each extra row adds one to `unit`). The markers split the suite cleanly, with nothing lost and nothing run twice.
- **The eval gate** builds a fresh index in an empty database (`477 to insert`) and scores the golden set with recorded answers: Class 3's 0.87 / 1.00 / 1.00, at no cost.
- **Two ✘ lines in a green gate.** The lines cut from the output above include `✘ g03 answerable insufficient_evidence declined or wrong source` and the same for g10, each with `↳ model-output-invalid: the model's reply did not match DiagnosisAnswer`. Those are Class 3's known misses: the recorded model's reply was cut off at the 512-token cap, and the guardrail turned it into a safe decline. 13 of 15 answerable questions is 0.87, above the 0.80 gate, so the job passes. A gate checks a score with a threshold, not every single question; a third miss (0.80) would still pass, a fourth (0.73) would fail it.
- **The service container** got a free local port, so it doesn't clash with your `make db-up` on 5432. It's removed when the job ends.

`make ci-local JOBS="lint unit"` runs only some jobs. If a step fails, the run stops there, and the later jobs show `–  (not run: an earlier job failed)`, as on GitHub.

### Step 6: Compare with Azure DevOps

No code. Open `ci/azure-pipelines.yml` next to your `ci.yml`. The table at its top maps each line. Find these three differences:

1. `needs: lint` is `dependsOn: Lint`, and each GitHub job is an Azure **stage** with one job.
2. GitHub has an action for uv (`astral-sh/setup-uv`). Azure installs it with a `script:` and adds it to the `PATH` with `##vso[task.prependpath]`.
3. Health checks: an Azure agent waits for a service container only if the container has a health check, and the pgvector image has none. So the Azure file adds the same `--health-cmd` flags under `options:`, as GitHub does, and, to be safe, a "Wait for pgvector" step before `make index`.

The Azure file hasn't been run on a real Azure DevOps agent. It's there to show the mapping.

### Step 7 (optional): Use it on GitHub for real

GitHub only reads workflows from `.github/workflows/` at the **root** of a repository. In your own fork or copy of the course repo:

```bash
# from the repo root
mkdir -p .github/workflows
cp classes/5-testing/start/.github/workflows/ci.yml .github/workflows/ci.yml
```

Keep `working-directory: classes/5-testing/start`: the jobs still run inside the project. Push a branch and open a pull request to see it run. **How far this is verified:** the course's `ci.yml` passes `actionlint`, and every job's commands pass with `make ci-local`. It hasn't been run on GitHub's own runners in this course, so treat your first real run as part of the exercise.

## Check your work

```bash
make lab N=4       # ✔ Lab 5.4   11/11 passing
make ci-local      # ✔ lint ✔ unit ✔ integration ✔ eval-gate
```

With all four labs done, the end of `make check` (Docker running) is:

```text
================== 250 passed, 6 skipped, 1 xfailed in 10.07s ==================
  ...
  ✔ Lab 5.1   12/12 passing
  ✔ Lab 5.2   13/13 passing
  ✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]
  ✔ Lab 5.4   11/11 passing
```

The 6 skipped tests are the 5 mock-ACL integration tests (`make acl-up`) and the optional WebRTC file.

## Stretch goals (if you finish early)

- Add a `paths-ignore: ["**/*.md"]` filter under `on: pull_request:`, so a docs-only change doesn't start the pipeline. Does the checker still pass?
- Upload the eval report as a build artifact: run `make eval ARGS=--json > eval.json`, then add a step with `actions/upload-artifact@v4`. (`make ci-local` skips `uses:` steps, so check the YAML with `make lab N=4`.)
- Remove `needs: lint` from `unit` and run `make lab N=4`. Read the failing check's message. Then put it back: why does the course keep the jobs in a chain, when parallel jobs would finish sooner?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `NOT DONE YET → TODO(lab5.4): Write the four jobs: ...` | `jobs:` is still empty | Start with Step 1 |
| `AssertionError: Missing jobs: ['unit', ...]. Use exactly these names: [...]` | A job is missing or named differently (`eval_gate`, `Unit`) | Use exactly `lint`, `unit`, `integration`, `eval-gate` |
| `yaml.parser.ParserError: while parsing a block mapping` ... `expected <block end>, but found '<block mapping start>'` | Indentation: a job or key is one space off | Jobs two spaces under `jobs:`, their keys two more; spaces only |
| ``AssertionError: unit must wait for lint: add `needs: lint` (Azure DevOps: dependsOn)`` with `assert 'lint' in ['lints']` | A typo in `needs:` | `needs: lint` |
| `KeyError: 'lints'` from `make ci-local` | The same typo: `needs:` names a job that doesn't exist | Fix the name in `needs:` |
| `AssertionError: unit got -m 'not db and not redis': it must leave out db, redis and eval tests` | `not eval` is missing | `-m "not db and not redis and not eval"` |
| `AssertionError: integration: set env FIELDASSIST_REQUIRE_DOCKER: "1", so a missing Docker fails` | The variable is missing, not `"1"`, or under a step | Put `env:` at the **job** level, with `"1"` in quotes |
| `AssertionError: The Makefile has no target(s): ['eval-index']` | A `make` target that doesn't exist | `make index`, then `make eval` (`make help` lists the targets) |
| ``AssertionError: eval-gate: run `make index`, then `make eval` `` | A step is missing or in the wrong order | Index before the eval |
| `✘ service pgvector did not become healthy in 90 s` from `make ci-local` | The image is still downloading, or Docker is slow | Run `docker pull pgvector/pgvector:pg17`, then try again |
| Inside the Dev Container, the eval-gate says `Can't reach Postgres at postgresql://course:course@host.docker.internal:...` | The container can't reach your laptop's published ports | Rebuild the Dev Container (it adds `host.docker.internal`); or run `make ci-local` in a laptop terminal |
| `AssertionError: eval-gate: set env FIELDASSIST_DATABASE_URL: postgresql://course:course@localhost:5432/knowledge ...` | The job has no `env:` with the database URL (or it's under the service) | Add `env:` at the **job** level, as in Step 4's answer |
| In `make ci-local`, the eval-gate's `make index` says `0 to insert` (it used your class database), or `make eval` says ``Can't reach Postgres at ... In CI: check the job's services: (pgvector) and env: (FIELDASSIST_DATABASE_URL).`` | `FIELDASSIST_DATABASE_URL` isn't in the job's `env:`, so the default `localhost:5432` was used, not the service | Add it to the job's `env:`, pointing at `localhost:5432`; `ci-local` rewrites that port to the service's |
| `make ci-local` stops at `make lint` with `1 file would be reformatted, ... files already formatted` (the number is how many files need it; a diff under `unformatted: File would be reformatted`) | A file you wrote today (often a test) isn't in ruff's format. CI lints every file, tests included | `make format`, then run `make ci-local` again |
