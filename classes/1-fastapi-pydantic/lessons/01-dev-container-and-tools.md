# Lesson 1.1: The Dev Container and your tools

> **In this lesson** you'll find your way around the Day 1 project and the four commands you'll use all day.
> **Time:** 10 min read + 5 min try-it · **You need:** the Dev Container open and `bash scripts/check-setup.sh` all ✔

## Why this matters

Today you build the intake service of the Field Diagnosis Assistant in five labs. Each lab ends with a test command that tells you whether you're done. If you know where the code lives and how the tests report progress, you spend the day on Python, not on hunting for files.

## The idea

### Four tools, one job each

| Tool | Job | .NET equivalent |
| --- | --- | --- |
| **Dev Container** | the same Python 3.12, tools and VS Code extensions for everyone | a shared build agent image |
| **uv** | installs packages into `.venv/` and runs commands in it | `dotnet` CLI + NuGet |
| **make** | short names for long commands: `make run`, `make check` | scripts in a `.csproj` or a `build.ps1` |
| **pytest** | runs the tests and shows your lab progress | `dotnet test` with xUnit |

You'll mostly type `make` commands. Each one is a single line in the `Makefile`, so nothing is hidden. For example, `make check` runs `uv run pytest`, and `make lab N=3` runs `uv run pytest -m lab1_3`.

### The project, mapped to ASP.NET Core

```text
start/
  basics/                this morning's small site directory (Lab 1.0)
  app/main.py            create_app(): builds the app       ≈ Program.cs
  app/config.py          Settings from FIELDASSIST_* vars   ≈ appsettings.json + IOptions<T>
  app/api/               routers: health, inspections, media ≈ controllers / MapGroup()
  app/models/            Pydantic request/response models    ≈ DTOs with validation
  app/services/          triage rules, ACL client, media     ≈ services you register in DI
  app/errors.py          error -> ProblemDetails             ≈ UseExceptionHandler()
  app/middleware.py      correlation IDs, request logs       ≈ app.Use(...)
  drills/                warm-ups for Labs 1.1 and 1.2
  tests/                 one test file per lab, plus test_smoke.py
  tests/conftest.py      shared fixtures                     ≈ WebApplicationFactory setup
```

### TODO markers and the progress reporter

Your work is marked in the code with **TODO markers** like `# TODO(lab1.3): …`. The comment lines under each marker tell you what to write. The starter code there raises `NotImplementedError("TODO(lab1.3): …")`.

When a test hits one of those, the **TODO reporter** in `tests/conftest.py` prints one friendly line instead of a long traceback. At the end it prints a progress table per lab.

> **Coming from C#:** A TODO marker is like a `throw new NotImplementedException()` left for you, and the reporter is like a test explorer grouped by trait.
> **Where it breaks:** Python only finds the missing code when a test runs that line. There's no compiler to list every unfinished method up front. Use your editor's search for `TODO(lab1.` instead.

## See it

List the commands. This is the real output of `make help`:

```text
  make help          Show this list of commands
  make setup         Install Python packages into .venv (run once)
  make run           Start the API with auto-reload on http://localhost:8000 (docs at /docs; PORT=8001 to change)
  make check         Run every test and show lab progress
  make lab           Run one lab's tests, e.g. `make lab N=3`
  make lint          Check code style with ruff
  make format        Auto-fix code style with ruff
  make openapi       Write the OpenAPI contract to openapi.json (used by the C# team)
  make docker-build  Build this service as a Docker image
  make docker-run    Run the image on the course network, as fielddx-class1:8000 (Ctrl+C stops it)
  make acl-up        Start the mock C# ACL (mock-acl:8080 on the course network)
  make acl-down      Stop the mock C# ACL
  make acl-logs      Follow the mock C# ACL logs
```

Run your first green check, the smoke tests:

```bash
uv run pytest tests/test_smoke.py
```

```text
tests/test_smoke.py ....                                                 [100%]

============================== 4 passed in 0.02s ===============================
```

Then run one lab's tests, for example the optional Lab 1.1. Each failure is one line that names the TODO:

```bash
make lab N=1
```

```text
____________________ test_parse_firmware_returns_three_ints ____________________
NOT DONE YET → TODO(lab1.1): Drop the leading 'R', split on '.' and return three ints.
  (search the code for 'TODO(lab1.1)')
...
FAILED tests/test_lab1_1_python_drills.py::test_top_n_sorts_by_count_then_name
================= 12 failed, 1 passed, 73 deselected in 0.10s ==================
================================= Lab progress =================================
  · Lab 1.1   1/13 passing   (optional practice)

  Optional practice still open:
    • TODO(lab1.1): Count each 'severity' value; return a plain dict.
    • TODO(lab1.1): Read the JSON file; wrap failures in SiteConfigError.
    • TODO(lab1.1): Return True if the firmware major is below 2.
    • TODO(lab1.1): Sort by count (high to low), then name; keep n.
    • TODO(lab1.1): Drop the leading 'R', split on '.' and return three ints.
    • TODO(lab1.1): Trim, lowercase and dedupe the symptoms.
```

The progress table and the "Not done yet" list always come last.

## Try it

1. In `start/`, run `make check` and read the **Lab progress** table at the very end. How many Lab 1.3 tests already pass?
2. Run `make run`, then open <http://localhost:8000/docs>. Expand `GET /health/live`, click **Try it out**, then **Execute**. You get `{"status": "ok"}`. Stop the server with Ctrl+C.
3. In VS Code, search the project for `TODO(lab1.1)` (Ctrl+Shift+F, or Cmd+Shift+F on a Mac). Open `drills/python_drills.py` and read the first marker's comment lines.

## Watch out

- **You ran `make` in the wrong folder** and got `make: *** No rule to make target 'check'`. Run `cd classes/1-fastapi-pydantic/start` first.
- **`make lab 3` runs no tests** and ends with `70 deselected`. Write `make lab N=3`, with `N=`.
- **The integration tests fail with `NOT DONE YET`.** They run only while the mock ACL is up. That's expected until Labs 1.3 and 1.4 are done; they're skipped otherwise.
- **VS Code underlines every import in red.** Pick the project's Python: F1 → **Python: Select Interpreter** → `start/.venv/bin/python`.

## Recap

- The Dev Container gives everyone the same Python 3.12, `uv`, `make` and Docker CLI.
- `make setup`, `make run`, `make check` and `make lab N=…` are the four commands you need today.
- The code is laid out like an ASP.NET Core app: factory, settings, routers, models, services, error handlers, middleware.
- `TODO(lab1.N)` marks your work; the reporter turns unfinished code into one `NOT DONE YET` line.

**Next:** [Lesson 1.2: Python essentials for C# developers](02-python-essentials-for-csharp.md)
