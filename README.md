# AI-Enabled Python Microservices

> **Start here.** Five days, one app, for C#/.NET engineers who are new to Python.
> Each day you add one slice to the same app: the **Field Diagnosis Assistant**.
> **Before Day 1:** set up your laptop with the [setup guide for Windows and Mac](SETUP.md) ([PDF](SETUP.pdf), about 45 minutes), then do the [pre-work](prework/README.md) (3–4 hours).

## What you'll build

A field technician stands at a radio-site rack. The repeater there is a Motorola MOTOTRBO SLR 5500, and it shows a fan alarm, with Tx power low. The technician sends an **inspection** from a phone: the site, the equipment, the symptoms and how bad it looks. A rack photo or a voice question can come with it.

Your Python service checks the inspection, gives it a priority, and opens a work order in the company's C# system of record. Over the five days it learns more. It finds the right manual pages and asks an AI model for step-by-step guidance with sources. It understands photos and speech, and tests prove all of it.

```mermaid
flowchart LR
    tech["Technician app<br/>(phone)"] -->|"JSON, photo, voice"| api["Field Diagnosis Assistant<br/>Python + FastAPI"]
    api -->|"work orders<br/>(Day 1)"| acl["C# ACL<br/>ASP.NET Core"]
    api -->|"manual search<br/>(Day 2)"| pg[("PGVector<br/>Postgres")]
    api -->|"guidance<br/>(Day 3)"| llm["Gemini<br/>via LangChain"]
    api -->|"answer cache<br/>(Day 4)"| redis[("Redis")]
```

The Python service is **stateless**: it keeps nothing between requests. The C# **ACL** (Anti-Corruption Layer) owns the work orders. PGVector holds the manuals, and Redis is only a cache. In the labs, our API talks to a built-in fake of the C# ACL; the trainer shows the real mock (a small ASP.NET Core app in Docker) on the projector. Most AI calls run on **recorded** answers or a deterministic **fake**, so they cost nothing. At the end of Days 3 and 4, and on Day 5, you call the real model yourself with a key the trainer gives you.

## The five days

Each day adds one slice. Its starter project already contains the earlier days' work, finished. So you start every morning level with everyone else, even if you didn't finish yesterday.

| Day | Title | What you add | Start here |
| --- | --- | --- | --- |
| 1 | [Build the Inspection API](classes/1-fastapi-pydantic/README.md) · FastAPI & Pydantic | validated intake API, ProblemDetails errors, safe calls to the C# ACL, image upload, audio streaming | [workbook](classes/1-fastapi-pydantic/WORKBOOK.md) · [slides (PDF)](classes/1-fastapi-pydantic/slides/deck.pdf) |
| 2 | [Make the Manuals Searchable](classes/2-vector-search/README.md) · PGVector, plus Pinecone | cleaning and flattening legacy data, embeddings, PGVector search | [workbook](classes/2-vector-search/WORKBOOK.md) · [slides (PDF)](classes/2-vector-search/slides/deck.pdf) |
| 3 | [Answer Questions With Sources](classes/3-langchain-rag/README.md) · LangChain & Gemini | retrieval-augmented answers with citations, declining when unsure | [workbook](classes/3-langchain-rag/WORKBOOK.md) · [slides (PDF)](classes/3-langchain-rag/slides/deck.pdf) |
| 4 | [Add Photos, Voice, and Caching](classes/4-multimodal/README.md) · multimodal AI & Redis | photo understanding, speech in and out, a Redis semantic cache | [workbook](classes/4-multimodal/WORKBOOK.md) · [slides (PDF)](classes/4-multimodal/slides/deck.pdf) |
| 5 | [Ship verify-rack](classes/5-capstone-v2/README.md) · a guided project: testing, live AI & CI | one feature taken all the way: every port of a rack from one photo, built, tested on recordings and live, run live with its bill, evaluated on 13 labelled photos, and gated | [workbook](classes/5-capstone-v2/WORKBOOK.md) · [slides (PDF)](classes/5-capstone-v2/slides/deck.pdf) |

Run `git pull` each morning: the trainer may update a day's folder before it runs, and publishes its solution after.

## Quick start

```bash
# 1. Open this repo in the Dev Container (see SETUP.md), then check your setup
#    (for a later day, add its number: bash scripts/check-setup.sh 4):
bash scripts/check-setup.sh

# 2. Go to the day's starter project and install it:
cd classes/1-fastapi-pydantic/start
make setup

# 3. Get your first green check. The full suite reports unfinished labs.
uv run pytest tests/test_smoke.py

# 4. Run the API and open http://localhost:8000/docs
make run
```

Then open the day's `WORKBOOK.md`. It takes you through the day one small step at a time, with hints and a check for every step. You can use Claude Code in VS Code as a tutor: see [using Claude Code in class](reference/claude-code-in-class.md).

`make help` lists every command. The [tooling cheat sheet](reference/tooling-cheatsheet.md) maps each one to its `dotnet` equivalent.

## Repo map

```text
README.md                  this page
CLAUDE.md                  puts Claude Code in tutor mode for this course
SETUP.md                   laptop setup for Windows and Mac, each morning, proxies, troubleshooting
prework/                   Python for C# engineers: 6 short lessons, exercises, self-check
reference/                 cheat sheets: Python vs C#, async, tooling, pytest vs xUnit, glossary
classes/
  1-fastapi-pydantic/
    README.md              the day at a glance, schedule, how to start, how to catch up
    WORKBOOK.md            the day, step by step, with hints and checks: start here (also as a PDF)
    lessons/               read before or during each lab block
    labs/                  step-by-step lab instructions
    slides/                the day's deck (deck.pdf)
    BUILD-PATH.md          the same labs as small nuggets, for Claude Code and catching up
    start/                 your project: basics/ for the morning, then the app, with TODO(labN.M) markers and tests
    solution/              the finished project (appears at 17:00 on the day)
mock-acl/                  the mock C# ACL (ASP.NET Core, .NET 10)
data/samples/              sample inspections, a rack photo, a voice clip
docker-compose.yml         mock ACL, Postgres + pgvector, Redis
scripts/check-setup.sh     checks your machine is ready (bash scripts/check-setup.sh N for Day N)
scripts/progress.sh        your progress: every lab of Days 3 to 5, done or to do (or name days: 1 2 3 4 5)
slides-theme/              shared slide theme
```

## How solutions arrive

You work in `classes/N-name/start/`. At 17:00 (Malaysia time) on each class day, the finished project is published as `classes/N-name/solution/`. Get it with:

```bash
git pull
```

The trainer doesn't change `start/` once the class has begun, so the pull only adds `solution/`. If Git still refuses with "Your local changes … would be overwritten", put your changes aside, pull, and bring them back:

```bash
git stash && git pull && git stash pop
```

Then compare your code with `solution/` at your own pace.

During the day, every lab can be skipped. Each day's README has a "Catch up" section that explains how. To see where you are across the days, run `bash scripts/progress.sh` from the repo root.

## Getting help

- **During class:** ask the trainer. Raise a hand, or post in the class chat with the command you ran and its full output.
- **Setup problems:** see the troubleshooting table in [SETUP.md](SETUP.md). Contact the trainer *before* class day if `bash scripts/check-setup.sh` still shows a ✘.
- **Python questions:** the [Python vs C# cheat sheet](reference/python-vs-csharp.md), the [pytest vs xUnit cheat sheet](reference/pytest-vs-xunit.md) and the [glossary](reference/glossary.md).
- **A test fails and you don't know why:** read the line after `NOT DONE YET` or `AssertionError`. Test messages say what to do next.
