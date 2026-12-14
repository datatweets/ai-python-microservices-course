# Pre-work: Python for C# engineers

> **At a glance**
> - **Time:** 3–4 hours, self-paced. Split it over a few evenings if you like.
> - **When:** before your first class. Each class assumes you've done it.
> - **What you need:** this repo, plus Docker and VS Code for the Dev Container, or any Python 3.12 install with `uv`.
> - **What you get:** a working setup, the Python you'll need on class day, and cheat sheets to keep open during labs.

## Why this pre-work exists

Each class is one day. We'd rather spend that day building the Field Diagnosis Assistant than learning `for` loops or fixing installs. This pack covers the Python basics a C#/.NET engineer is missing. Every example already uses the course domain: sites like `SITE-0042`, technicians like `TECH-0007`, and the Motorola SLR 5500 repeaters at Northwind's radio sites.

You don't need to memorize anything. Aim to *recognize* the syntax, so that the labs feel familiar.

## How to do it

1. Do **Step 0** first. Setup problems are much easier to fix at home than on class day.
2. Read the lessons in order. Each one is a 5–10 minute read plus a short "Try it".
3. Type the examples yourself in a REPL or a scratch file. Copy-paste is fine, but run everything.
4. Do the exercises in [`exercises.py`](exercises.py). The file checks your answers.
5. Take the [self-check](self-check.md). It tells you what to re-read.

Keep the [reference sheets](../reference/) open while you work. They're short side-by-side tables of Python and C#.

## Step 0: Check your setup (20–30 min)

1. Follow [`../SETUP.md`](../SETUP.md) to open this repo in the **Dev Container**. A Dev Container is a Docker container that VS Code opens your folder inside, with Python 3.12, `uv` and every tool preinstalled.
2. In the VS Code terminal (inside the container), run the setup check from the repo root:

   ```bash
   bash scripts/check-setup.sh
   ```

3. Every line should start with ✔. Each ✘ line prints a fix. If you're still stuck after trying the fix, contact your trainer *before* class day with the full output.

> **No Docker? Use the fallback.** Any Python 3.12 install with `uv` works for the pre-work. Install `uv` with its [official installer](https://docs.astral.sh/uv/getting-started/installation/) (on a Mac or in Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`), then let it fetch Python for you:
>
> ```bash
> uv python install 3.12
> uv run --no-project --python 3.12 python --version     # Python 3.12.x
> ```
>
> Wherever a lesson says `python file.py`, write `uv run --no-project --python 3.12 python file.py` instead. You'll still want the Dev Container for class day, because later labs use Docker for Postgres, Redis and the container tests.

## Checklist

| Done | Step | Time |
| --- | --- | --- |
| [ ] | **Step 0:** Dev Container open, `bash scripts/check-setup.sh` all ✔ | 20–30 min |
| [ ] | [01 Running Python](01-running-python.md): REPL, scripts, modules, `uv`, virtual environments, `pyproject.toml` | 15 min |
| [ ] | [02 Syntax tour for C# developers](02-syntax-tour.md): indentation, type hints, `None`, f-strings, `match`, functions, truthiness | 15 min |
| [ ] | [03 Collections](03-collections.md): list, dict, set, tuple, slicing, comprehensions vs LINQ, `sorted` | 15 min |
| [ ] | [04 Classes and types](04-classes-and-types.md): classes, `@dataclass`, `Enum`, type hints, `Protocol`, modules and packages | 15 min |
| [ ] | [05 Errors and resources](05-errors-and-resources.md): exceptions, `raise … from`, `with`, async at a glance | 15 min |
| [ ] | [06 A taste of testing](06-testing-taste.md): pytest vs xUnit, running one test | 15 min |
| [ ] | [Exercises](exercises.py): 12 small functions, checked by the file itself | 60–75 min |
| [ ] | [Self-check](self-check.md): 10 quick questions | 10–15 min |
| [ ] | Skim the [reference sheets](../reference/) so you know what's there | 15 min |

**Total:** about 3 to 3¾ hours.

## Running the exercises

From the repo root:

```bash
python prework/exercises.py                                     # in the Dev Container
uv run --no-project --python 3.12 python prework/exercises.py   # fallback
```

You'll see one line per exercise and a score:

```text
✔ 1  is_valid_site_id
✘ 2  mask_serial: mask_serial('524TQK0042') returned '524TQK0042', expected '524****042'
✘ 3  parse_version: not done yet (Exercise 3: write parse_version)
...
Score: 1/12
```

Each exercise names the lesson that teaches what it needs. When you're done, or truly stuck, compare with [`exercises_solutions.py`](exercises_solutions.py). Please try first; the struggle is where the learning happens.

## Reference sheets

- [Python vs C# cheat sheet](../reference/python-vs-csharp.md): syntax, types, collections, classes, errors, packaging
- [Async Python vs C#](../reference/async-python-vs-csharp.md): `Task` vs coroutine, `WhenAll` vs `gather`, cancellation, the event loop
- [Tooling cheat sheet](../reference/tooling-cheatsheet.md): `uv`, `make`, `pytest`, `ruff` and their `dotnet` equivalents
- [Glossary](../reference/glossary.md): every term the course introduces, in plain words
