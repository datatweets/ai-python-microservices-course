# Tooling cheat sheet

> **At a glance:** the commands you'll type during the course, each next to its `dotnet` equivalent.
> Run project commands from the class project folder, for example `classes/1-fastapi-pydantic/start/`. That's where `pyproject.toml` and the `Makefile` live.

## The course `make` targets

**`make`** runs named shortcuts (targets) from a `Makefile`. Run them inside the class project folder, for example `classes/1-fastapi-pydantic/start/`. Type `make help` to list them. This table quotes the Day 1 `Makefile` exactly.

| Command | What it runs | Closest .NET habit |
| --- | --- | --- |
| `make help` | lists every target with a one-line description | `dotnet --help` |
| `make setup` | `uv sync` | `dotnet restore` |
| `make run` | `uv run fastapi dev app/main.py --host 0.0.0.0 --port $(PORT)` (`PORT` is 8000; `make run PORT=8001` to change) | `dotnet watch run` |
| `make check` | `uv run pytest` | `dotnet test` |
| `make lab N=3` | `uv run pytest -m lab1_3` (in Day 1) | `dotnet test --filter Category=Lab1_3` |
| `make lint` | `uv run ruff check . && uv run ruff format --check .` | build with analyzers on |
| `make format` | `uv run ruff format . && uv run ruff check --fix .` | `dotnet format` |
| `make openapi` | `uv run python -m app.export_openapi openapi.json` | Swashbuckle CLI `swagger tofile` |
| `make docker-build` | `docker build -t fielddx-class1 .` | `dotnet publish -t:PublishContainer` |
| `make docker-run` | `docker run --rm --name fielddx-class1 --network fielddx-course_default fielddx-class1` (reached as `fielddx-class1:8000` from the Dev Container) | `docker run` |
| `make acl-up` | `docker compose -f ../../../docker-compose.yml up -d --build mock-acl` (reached as `mock-acl:8080` on the course network) | `dotnet run --project mock-acl` |
| `make acl-down` | `docker compose -f ../../../docker-compose.yml stop mock-acl` | Ctrl+C on the mock |
| `make acl-logs` | `docker compose -f ../../../docker-compose.yml logs -f mock-acl` | watching the console |

### Lab numbers, TODO markers and test markers

Each class's `Makefile` sets `CLASS := 1` (or 2, 3 …). So inside the Day 1 folder, `make lab N=3` means Lab 1.3. The three spellings of that lab are:

| Where | Spelling | Example |
| --- | --- | --- |
| Lab title and README | `Lab 1.3` | `labs/lab-1-3-intake-api/README.md` |
| TODO comments in the code | `TODO(lab1.3)` | search for `TODO(lab1.3)` in your editor |
| pytest marker | `lab1_3` | `uv run pytest -m lab1_3` |

## uv: Python, packages and environments

| Task | uv | dotnet / NuGet |
| --- | --- | --- |
| Create a project | `uv init name --python 3.12` | `dotnet new console -n Name` |
| Install what the lock file says | `uv sync` | `dotnet restore` |
| Install without dev tools | `uv sync --no-dev` | restore without the test project |
| Add a package | `uv add httpx` | `dotnet add package X` |
| Add a pinned version | `uv add "httpx==0.29.0"` | `dotnet add package X --version 1.2.3` |
| Add a dev-only package | `uv add --dev pytest` | add it to the test project only |
| Remove a package | `uv remove httpx` | `dotnet remove package X` |
| Upgrade one package in the lock | `uv lock --upgrade-package httpx` | `dotnet add package X` (newer version) |
| Show the dependency tree | `uv tree` | `dotnet list package --include-transitive` |
| Run a command in the project's environment | `uv run python main.py`, `uv run pytest` | `dotnet run`, `dotnet test` |
| Run Python outside any project | `uv run --no-project --python 3.12 python file.py` | `dotnet fsi script.fsx` |
| Run a tool once without installing it | `uvx ruff check .` (= `uv tool run`) | `dnx tool` / `dotnet tool exec` |
| Install a Python version | `uv python install 3.12` | install a .NET SDK |
| List Python versions | `uv python list` | `dotnet --list-sdks` |
| Pin the Python version | `uv python pin 3.12` (writes `.python-version`) | `global.json` |
| Export for pip users | `uv export --no-hashes -o requirements.txt` | (none) |
| Pip fallback install | `pip install -r requirements.txt` | (none) |

Activating the environment by hand is optional: `source .venv/bin/activate`, then `deactivate`. `uv run` does it for each command.

## pytest: tests

Prefix with `uv run` when you're not inside an activated environment. File and test names below are from Day 1.

| Task | pytest | dotnet test |
| --- | --- | --- |
| Run all tests | `pytest` | `dotnet test` |
| Quieter / more detail | `pytest -q` / `pytest -v` | `-v q` / `-v n` |
| One file | `pytest tests/test_lab1_3_intake_api.py` | `--filter FullyQualifiedName~Lab1_3` |
| One test | `pytest tests/test_lab1_3_intake_api.py::test_post_valid_inspection_returns_201` | `--filter Name=PostValidInspection` |
| Name contains a word | `pytest -k priority` | `--filter Name~Priority` |
| By marker (category) | `pytest -m lab1_3` | `--filter Category=Lab1_3` |
| Stop at first failure | `pytest -x` | (none) |
| Re-run only last failures | `pytest --lf` | (none) |
| Show `print()` output | `pytest -s` | test output pane |
| Shorter tracebacks | `pytest --tb=short` (or `line`) | (none) |
| List tests without running | `pytest --collect-only -q` | `dotnet test --list-tests` |
| Drop into the debugger on failure | `pytest --pdb` | (debug test in the IDE) |
| List registered markers | `pytest --markers` | (none) |

## ruff: lint and format

| Task | ruff | .NET |
| --- | --- | --- |
| Lint | `ruff check .` | analyzers on build |
| Lint and auto-fix | `ruff check --fix .` | `dotnet format analyzers` |
| Format files | `ruff format .` | `dotnet format whitespace` |
| Check formatting only (CI) | `ruff format --check .` | `dotnet format --verify-no-changes` |
| Explain a rule | `ruff rule F401` | look up the `CA`/`IDE` rule |
| Silence one line | `# noqa: F401` at line end | `#pragma warning disable` |

## mypy: type checking

| Task | mypy | .NET |
| --- | --- | --- |
| Check the app | `mypy app` | compiler type checks |
| Ignore one line | `# type: ignore[arg-type]` | `!` / `#pragma warning disable` |

## Running the API

| Task | Command | .NET |
| --- | --- | --- |
| Dev server with reload | `uvicorn app.main:app --reload --port 8000` | `dotnet watch run` |
| Production-style server | `uvicorn app.main:app --host 0.0.0.0 --port 8000` | `dotnet run -c Release` |
| FastAPI CLI, dev mode | `fastapi dev app/main.py` | `dotnet watch run` |
| FastAPI CLI, prod mode | `fastapi run app/main.py` | `dotnet run -c Release` |
| Swagger UI | <http://localhost:8000/docs> | `/swagger` |
| OpenAPI JSON | <http://localhost:8000/openapi.json> | `/swagger/v1/swagger.json` |

`app.main:app` means "module `app.main`, variable `app`". The `fastapi` command comes with the `fastapi[standard]` extra, which the course projects install. `make run` uses `fastapi dev`, which starts uvicorn with auto-reload.

## Calling the API from a terminal

| Task | Command |
| --- | --- |
| Health check | `curl -s localhost:8000/health/live` |
| POST a sample inspection | `curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" -d @data/samples/inspection-valid.json` |
| Send a correlation ID | add `-H "X-Correlation-ID: demo-123"` |
| See response headers | add `-i` |
| Upload an image (multipart) | `curl -s -F "file=@data/samples/rack-photo.png" localhost:8000/api/v1/inspections/<id>/images` |
| Pretty-print JSON | pipe into `python -m json.tool` |

## Python itself

| Task | Command |
| --- | --- |
| Start the REPL | `python` (exit with `exit()` or Ctrl+D) |
| Run a script | `python file.py` |
| Run a module | `python -m json.tool`, `python -m pytest` |
| Run one line | `python -c "import sys; print(sys.version)"` |
| Which Python is this? | `python -c "import sys; print(sys.executable)"` |
| Help on anything (in the REPL) | `help(str.split)`, `dir(obj)` |
