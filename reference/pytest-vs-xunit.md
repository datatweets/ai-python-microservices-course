# pytest vs xUnit cheat sheet

> **At a glance:** what you know from xUnit, NUnit, Moq, `WebApplicationFactory` and Testcontainers for .NET, next to its pytest equivalent, with the names our course code uses. Used all week, most of all on Day 5; see the [tooling cheat sheet](tooling-cheatsheet.md) for the `pytest` command-line flags.
> **Read the "Where it breaks" column:** that's where C# habits cause bugs in Python tests.

## Writing tests

| xUnit / NUnit | pytest | Where it breaks |
| --- | --- | --- |
| `[Fact] public void Name()` | `def test_name() -> None:` in a `test_*.py` file | No class or attribute needed: the `test_` prefix is the marker |
| `Assert.Equal(expected, actual)` | `assert actual == expected` | Plain `assert`; pytest shows both sides on failure. Add a message: `assert x, "what went wrong"` |
| `Assert.True(set.IsSubsetOf(other))` | `assert cited <= retrieved` | `<=` is subset, `<` is a **strict** subset |
| `Assert.Throws<T>(() => ...)` | `with pytest.raises(T):` | A `with` block, not a lambda; add `match="regex"` to check the message |
| `await Assert.ThrowsAsync<T>(...)` | `with pytest.raises(T): await ...` inside an `async def` test | Our `asyncio_mode = "auto"` runs `async def` tests with no marker |
| `async Task` test | `async def test_...` | Same idea; pytest-asyncio provides the event loop |
| `[Theory]` + `[InlineData(...)]` (NUnit `[TestCase]`) | `@pytest.mark.parametrize(("a", "b"), [(1, 2), ...])` | Each row is its own test, named `test_x[id]`; set ids with `pytest.param(..., id="...")` |
| `[MemberData]` / `[ClassData]` | `parametrize` over a list built in code (`INVALID_PAYLOADS`) | A bad row is a **collection error** that stops the whole run |
| `[Fact(Skip = "reason")]` | `@pytest.mark.skip(reason="...")` | Static skip |
| `Assert.Skip(...)` (xUnit v3) / `Assert.Ignore` | `pytest.skip("...")` inside a test or fixture | Our `skip_without_docker` does this |
| a test that asserts the current wrong behavior, with a `// BUG` comment | `@pytest.mark.xfail(strict=True, raises=AssertionError, reason="...")` | A first-class "known bug" result; `strict=True` fails the run when the bug is fixed (`XPASS(strict)`); `raises=` keeps other errors real failures |
| `[Trait("Category", "Db")]` | `@pytest.mark.db`, or `pytestmark = pytest.mark.lab5_2` for a whole file | Markers are registered in `pyproject.toml` |
| `dotnet test --filter Category=Db` | `pytest -m db` | `-m` takes Boolean expressions: `-m "not db and not redis"` |
| `--filter Name~Priority` | `pytest -k priority` | `-k` also matches parametrize ids: `-k smoke-moves-up` |

## Setup, teardown and sharing

| xUnit / NUnit | pytest | Where it breaks |
| --- | --- | --- |
| constructor + `IDisposable` (per test) | a fixture: `@pytest.fixture def x(): ... yield value ... cleanup` | Injected by **parameter name**, not by type |
| `IClassFixture<T>` | `@pytest.fixture(scope="module")` (a file plays the role of the test class) | The **fixture** declares its scope, not the test |
| `ICollectionFixture<T>` / an assembly fixture | `@pytest.fixture(scope="session")` | Shared by every test that names it, in the whole run |
| `IAsyncLifetime.InitializeAsync/DisposeAsync` | the code before and after `yield` in a fixture | Put `yield` **inside** a `with` block, or the resource is already closed |
| a shared base class or `TestFixture` setup | fixtures in `tests/conftest.py` | Visible to every test below that folder, with no import |
| a builder or factory you configure per test | a **factory fixture**: the fixture returns a function (`api_client(acl=..., **changes)`) | Close what the factory opened after `yield` |
| `[SetUp]` running before each test automatically | `@pytest.fixture(autouse=True)` | Use sparingly: hidden setup is hard to read |
| `Path.GetTempPath()` + cleanup | the built-in `tmp_path` fixture | A fresh folder per test, deleted by pytest |
| setting an env var and restoring it | the built-in `monkeypatch.setenv(...)` / `setattr(...)` | Undone after the test automatically |
| `ITestOutputHelper` | `print()` + `pytest -s`, or the `capsys` / `caplog` fixtures | pytest captures output unless you pass `-s` |

## Test doubles

| .NET | Our pytest code | Where it breaks |
| --- | --- | --- |
| a hand-written fake implementing `IAclClient` | `FakeAclClient` (`app/services/fake_acl.py`) | No interface: duck typing. A fake that drifts from the real class only fails at run time |
| Moq `Verify(x => x.Create(...), Times.Once)` | a **spy**: assert on `fake_acl.calls` after the act | Assert on what was recorded; nothing to set up beforehand |
| Moq `Setup(...).Returns(...)` | `unittest.mock.Mock` exists, but we prefer fakes | Mocks of our own code test what you **believe** it does |
| `services.AddSingleton<IAclClient>(fake)` in `ConfigureTestServices` | `app.dependency_overrides[get_acl_client] = lambda: fake` | Key by the dependency **function**, not by a class |
| `WebApplicationFactory<Program>.CreateClient()` | `TestClient(create_app(settings))` in a `with` block | `with` runs the app's startup and shutdown |
| WireMock.NET / a stub `HttpMessageHandler` | `respx`: `respx.post(url).mock(side_effect=[...])` | One `side_effect` item per call, retries included |
| a counting fake LLM | `FakeDiagnosisLLM.calls` | Counts real model runs: assert `llm.calls == 1` |
| recorded HTTP (VCR, WireMock recordings) | `recorded` mode: `data/recordings/` keyed by a hash of the prompt or the image | A changed prompt misses its recording instead of answering differently |

## Containers and CI

| .NET | pytest / our project | Where it breaks |
| --- | --- | --- |
| Testcontainers for .NET: `new PostgreSqlBuilder().WithImage(...).Build()` | `with PostgresContainer(PGVECTOR_IMAGE, ..., driver=None) as postgres:` | `driver=None` gives a plain `postgresql://` URL for psycopg 3 |
| `container.GetConnectionString()` | `postgres.get_connection_url()`; `get_container_host_ip()` + `get_exposed_port(6379)` | Never hard-code `localhost:5432`: that's your class database |
| Respawn (reset the database between tests) | a function fixture that `TRUNCATE`s (`knowledge_db`) or `FLUSHDB`s (`cache_redis`) | Only ever on a database named `*_test` |
| Ryuk (same in .NET) | `testcontainers/ryuk`, started automatically | Removes containers even if pytest crashes |
| `dotnet test --filter Category!=Integration` | `uv run pytest -m "not db and not redis and not eval"` (`make test-unit`) | |
| `dotnet test --filter Category=Integration` | `uv run pytest -m "db or redis"` (`make test-integration`) | Set `FIELDASSIST_REQUIRE_DOCKER=1`, so a missing Docker fails |
| `dotnet format --verify-no-changes` | `make lint` (`ruff check` + `ruff format --check`) | |
| `dotnet restore --locked-mode` | `uv sync --locked` | Fails if `uv.lock` is out of date |
| Azure DevOps `dependsOn:` | GitHub Actions `needs:` | Each GitHub job is a fresh machine |
| `pool: vmImage: ubuntu-latest` | `runs-on: ubuntu-latest` | Linux runners have Docker; Windows and macOS runners don't run Linux containers |
| `resources: containers:` + `services:` | `services:` on the job | Both wait for a service's health check, if it has one; the pgvector image has none, so add `--health-cmd` under `options:` |
| a coverage threshold as a quality gate | `make eval` thresholds (answerable ≥ 0.80, abstention ≥ 0.75, injection = 1.00) | A golden set is a sample: read the report, not just the score |

## Commands you'll use

| Task | Command |
| --- | --- |
| One lab | `make lab N=2` (= `uv run pytest -m lab5_2`) |
| One step's tests | `uv run pytest -m lab5_2 -k "seeded or filters"` |
| See fixture setup and teardown, with scopes | `uv run pytest -m lab5_2 --setup-show` |
| The slowest tests | `uv run pytest --durations=5` |
| Reasons for skips, xfails and xpasses | `uv run pytest -rsxX` |
| Accept an API contract change | `make snapshot`, then `git diff contracts/` |
| Everything, Docker required | `make test-all` |
| Dry-run the CI workflow | `make ci-local` (`JOBS="lint unit"`) |
