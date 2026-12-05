# Pre-work 1: Running Python

> **In this lesson** you'll run Python three ways and learn how `uv` manages a project, compared with the `dotnet` CLI and NuGet.
> **Time:** 10 min read + 5 min try-it · **You need:** the Dev Container from Step 0, or Python 3.12 and `uv` installed

## Why this matters

On class day you'll start the Field Diagnosis Assistant with `make run` and test it with `make check`. Both commands call `uv`, Python's project tool. If you know what `uv` does underneath, an error message about a missing package or the wrong Python version won't slow you down.

## The idea

### Three ways to run code

1. **The REPL** (read-eval-print loop) is an interactive prompt. You type one line, and Python prints the result. Start it with `python`. Exit with `exit()` or Ctrl+D.
2. **A script** is a `.py` file you run from top to bottom with `python file.py`.
3. **A module run** uses `python -m name`. It finds an installed module by name and runs it as a script. You'll see `python -m pytest` often.

A **module** is one `.py` file. Its name is the file name without `.py`.

> **Coming from C#:** The REPL is like `dotnet fsi` or the C# Interactive window. A script is like a top-level-statements `Program.cs`, but there is no compile step. Python reads the file and runs it straight away.
> **Where it breaks:** There's no build that catches type errors before you run. A typo in a rarely used branch fails only when that line runs. Tools like `ruff` and `mypy` give back some of that safety.

### `uv`: one tool for Python, packages and environments

**`uv`** is a fast command-line tool that installs Python versions, adds packages and runs commands in your project. It plays the role of the `dotnet` CLI plus NuGet.

| You want to… | .NET | Python with `uv` |
| --- | --- | --- |
| Create a project | `dotnet new console` | `uv init` |
| Add a package | `dotnet add package Polly` | `uv add httpx` |
| Remove a package | `dotnet remove package Polly` | `uv remove httpx` |
| Restore packages | `dotnet restore` | `uv sync` |
| Run the app | `dotnet run` | `uv run python main.py` |
| Run a tool from the project | `dotnet tool run x` | `uv run pytest` |
| Pin the runtime version | `global.json` | `.python-version` |
| Package registry | nuget.org | PyPI (pypi.org) |

### Virtual environments

A **virtual environment** is a folder (usually `.venv/`) that holds one Python interpreter link plus the packages for *one* project. Python looks for imports only in the environment that is running. So each project gets its own environment, and two projects can use different package versions.

`uv sync` creates `.venv/` and installs exactly what the lock file says. `uv run` uses `.venv/` for you, so you rarely need to "activate" it. (Activating means running `source .venv/bin/activate`, which puts that environment's `python` first on your `PATH`.)

> **Coming from C#:** NuGet keeps packages in a shared cache, and each build picks the right versions for that project. Python has no build step to do that. The `.venv/` folder *is* the resolved set of packages your code will import.
> **Where it breaks:** You never commit `.venv/`, just as you never commit `bin/` and `obj/`. You commit `pyproject.toml` and `uv.lock`, and anyone can rebuild `.venv/` with `uv sync`.

### `pyproject.toml` is your `.csproj`

**`pyproject.toml`** is the project file. It names the project, the Python version and the dependencies. Tools such as `pytest` and `ruff` keep their settings in it too. **`uv.lock`** records the exact version of every package, including the packages your packages need. It's like `packages.lock.json`.

```xml
<!-- FieldAssist.csproj -->
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Polly" Version="8.5.2" />
  </ItemGroup>
</Project>
```

```toml
# pyproject.toml
[project]
name = "field-assist"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi==0.165.0",
    "httpx==0.29.0",
]

[dependency-groups]
dev = ["pytest==9.2.0", "ruff==0.17.6"]   # needed only while developing, like a test project's packages

[tool.uv]
package = false            # an app, not a library to publish

[tool.pytest.ini_options]
testpaths = ["tests"]      # tool settings live here too, like a .runsettings file
```

## See it

Save this as `triage.py` in any folder:

```python
"""Print a one-line summary for an inspection."""
import sys


def summarize(site_id: str, severity: str) -> str:
    """Return a short summary line."""
    return f"{site_id}: severity={severity}"


if __name__ == "__main__":
    site = sys.argv[1] if len(sys.argv) > 1 else "SITE-0042"
    print(summarize(site, "high"))
```

Run it with and without an argument:

```bash
python triage.py              # in the Dev Container
uv run --no-project --python 3.12 python triage.py SITE-0017   # anywhere with uv
```

```text
SITE-0042: severity=high
SITE-0017: severity=high
```

`if __name__ == "__main__":` means "only when this file is run directly". When another file imports `triage`, the `print` line doesn't run. `sys.argv` is the command-line arguments list, like `args` in `Main(string[] args)`. One difference: `sys.argv[0]` is the script name.

## Try it

1. Start the REPL with `python` and type these lines one at a time. The REPL prints each value without `print`.

   ```python
   1 + 1
   "SITE-" + "0042"
   len(["PA fan alarm", "Tx power low"])
   ```

   You'll see `2`, `'SITE-0042'` and `2`.
2. Run a standard-library module. Pretty-print some JSON:

   ```bash
   echo '{"siteId":"SITE-0042","severity":"high"}' | python -m json.tool
   ```

3. In a scratch folder, make a project and add a package. Then look inside `pyproject.toml`:

   ```bash
   uv init fieldnotes --python 3.12 && cd fieldnotes
   uv add httpx
   uv run python -c "import httpx; print(httpx.__version__)"
   cat pyproject.toml
   ```

## Watch out

- **`python` runs a different Python than you expect.** Use `uv run python …` inside a project. It always uses that project's `.venv/`.
- **`ModuleNotFoundError: No module named 'httpx'`.** The package isn't in the environment that's running. Run `uv sync` (or `uv add httpx`), then use `uv run`.
- **You edited `pyproject.toml` by hand.** Run `uv sync` afterward so `uv.lock` and `.venv/` match. Prefer `uv add` and `uv remove`; they update all three.
- **You committed `.venv/`.** Remove it from Git and add it to `.gitignore`. It's machine-specific, like `bin/`.

## Recap

- The REPL tries one line, a script runs a file, and `python -m` runs a module by name.
- `uv` covers the jobs of the `dotnet` CLI and NuGet: `uv add`, `uv sync`, `uv run`.
- A virtual environment (`.venv/`) holds one project's packages. Rebuild it with `uv sync`; never commit it.
- `pyproject.toml` is the `.csproj`; `uv.lock` is the lock file.

**Next:** [Pre-work 2: Syntax tour for C# developers](02-syntax-tour.md)
