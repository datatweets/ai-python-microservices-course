# AI-Enabled Python Microservices

> **Start here.** Five standalone one-day classes for C#/.NET engineers who are new to Python.
> In each class you add one slice to the same app: the **Field Diagnosis Assistant**.
> **Before your first class:** do the [pre-work](prework/README.md) (3–4 hours) and run the [setup check](SETUP.md).

## What you'll build

A field technician stands at a radio-site rack. The Northwind RX-200 transceiver shows a fan alarm, and Tx power is low. The technician sends an **inspection** from a phone: the site, the equipment, the symptoms and how bad it looks. A rack photo or a voice question can come with it.

Your Python service checks the inspection, gives it a priority, and opens a work order in the company's C# system of record. Over the five classes it learns more. It finds the right manual pages and asks an AI model for step-by-step guidance with sources. It understands photos and speech, and tests prove all of it.

```mermaid
flowchart LR
    tech["Technician app<br/>(phone)"] -->|"JSON, photo, voice"| api["Field Diagnosis Assistant<br/>Python + FastAPI"]
    api -->|"work orders<br/>(Class 1)"| acl["C# ACL<br/>ASP.NET Core"]
    api -->|"manual search<br/>(Class 2)"| pg[("PGVector<br/>Postgres")]
    api -->|"guidance<br/>(Class 3)"| llm["Gemini<br/>via LangChain"]
    api -->|"answer cache<br/>(Class 4)"| redis[("Redis")]
```

The Python service is **stateless**: it keeps nothing between requests. The C# **ACL** (Anti-Corruption Layer) owns the work orders. PGVector holds the manuals, and Redis is only a cache. In class, a small mock of the C# ACL runs in Docker. Every AI call has an offline **fake** mode, so nothing costs money unless you turn it on.

## The classes

Each class stands alone. Its starter project already contains the earlier classes' work, so you can join at any class. If you take them all, this is the recommended order.

| # | Class | What you add | Folder |
| --- | --- | --- | --- |
| 1 | Modern Python Backend (FastAPI & Pydantic) | validated intake API, ProblemDetails errors, calls to the C# ACL, image upload, audio streaming | [`classes/1-fastapi-pydantic/`](classes/1-fastapi-pydantic/README.md) |
| 2 | Vector Databases & Semantic Search | cleaning and flattening legacy data, embeddings, PGVector search (plus a Pinecone lab) | [`classes/2-vector-search/`](classes/2-vector-search/README.md) |
| 3 | LLM Orchestration (LangChain & Gemini) | chunking and embeddings, retrieval-augmented answers with citations, declining when unsure | [`classes/3-langchain-rag/`](classes/3-langchain-rag/README.md) |
| 4 | Multimodal AI & API Integration | photo understanding, speech in and out, a WebRTC demo, Redis semantic cache | [`classes/4-multimodal/`](classes/4-multimodal/README.md) |
| 5 | Python QA & Integration Testing | unit, contract and container tests in CI, plus an end-to-end run of the whole assistant | [`classes/5-testing/`](classes/5-testing/README.md) |

A class folder appears in this repo shortly before that class runs. Run `git pull` to get it.

## Quick start

```bash
# 1. Open this repo in the Dev Container (see SETUP.md), then check your setup
#    (for a later class, add its number: bash scripts/check-setup.sh 4):
bash scripts/check-setup.sh

# 2. Go to the class's starter project and install it:
cd classes/1-fastapi-pydantic/start
make setup

# 3. See your progress: the smoke tests pass, the lab tests wait for you.
make check

# 4. Run the API and open http://localhost:8000/docs
make run
```

`make help` lists every command. The [tooling cheat sheet](reference/tooling-cheatsheet.md) maps each one to its `dotnet` equivalent.

## Repo map

```text
README.md                  this page
SETUP.md                   Dev Container or local setup, proxies, troubleshooting
prework/                   Python for C# engineers: 6 short lessons, exercises, self-check
reference/                 cheat sheets: Python vs C#, async, tooling, pytest vs xUnit, glossary
classes/
  1-fastapi-pydantic/
    README.md              the day at a glance, schedule, how to start, how to catch up
    lessons/               read before or during each lab block
    labs/                  step-by-step lab instructions
    slides/                the day's deck (deck.md and deck.pdf)
    quiz.md                end-of-day quiz
    start/                 your project: code with TODO(labN.M) markers and tests
    solution/              the finished project (appears at the end of the day)
mock-acl/                  the mock C# ACL (ASP.NET Core, .NET 10)
data/samples/              sample inspections, a rack photo, a voice clip
docker-compose.yml         mock ACL, Postgres + pgvector, Redis
scripts/check-setup.sh     checks your machine is ready (bash scripts/check-setup.sh N for Class N)
slides-theme/              shared slide theme
```

## How solutions arrive

You work in `classes/N-name/start/`. At the end of each class day, the trainer publishes the finished project as `classes/N-name/solution/`. Get it with:

```bash
git pull
```

The trainer doesn't change `start/` once the class has begun, so the pull only adds `solution/`. If Git still refuses with "Your local changes … would be overwritten", put your changes aside, pull, and bring them back:

```bash
git stash && git pull && git stash pop
```

Then compare your code with `solution/` at your own pace.

During the day, every lab can be skipped. Each class README has a "Catch up" section that explains how.

## Getting help

- **During class:** ask the trainer. Raise a hand, or post in the class chat with the command you ran and its full output.
- **Setup problems:** see the troubleshooting table in [SETUP.md](SETUP.md). Contact the trainer *before* class day if `bash scripts/check-setup.sh` still shows a ✘.
- **Python questions:** the [Python vs C# cheat sheet](reference/python-vs-csharp.md), the [pytest vs xUnit cheat sheet](reference/pytest-vs-xunit.md) and the [glossary](reference/glossary.md).
- **A test fails and you don't know why:** read the line after `NOT DONE YET` or `AssertionError`. Test messages say what to do next.
