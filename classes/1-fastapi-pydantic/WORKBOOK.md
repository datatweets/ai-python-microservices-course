# Day 1 workbook: Build the Inspection API

> **At a glance**
>
> - **You build:** first a small site directory, to learn Pydantic and FastAPI one idea at a time. Then the front door of the Field Diagnosis Assistant: a technician's phone sends an inspection, and your API checks it, gives it a priority, opens a work order, and accepts a rack photo.
> - **You learn:** Pydantic models and validation, FastAPI from a first endpoint up (path and query parameters, request bodies, status codes, tests, dependency injection), then async Python, clean error responses, safe retries and file uploads.
> - **You need:** the course repo open in VS Code's Dev Container, and Docker running.
> - **You work in:** `classes/1-fastapi-pydantic/start`

## How this workbook works

Every part has two halves:

- **Learn it** explains the idea, with a small example you can run. Read it before you write code.
- **Build it** is a list of steps. Each step has a goal, a file, a starting snippet, a check, and hints.

Each step is marked with what you do:

| Mark | What it means |
| --- | --- |
| **Build** | You write it. Use the hints, one at a time, only when you're stuck. |
| **Type along** | The trainer writes it on the projector and you type with them. |
| **Paste** | The trainer shares the code. You paste it, run the check, and read it together. |
| **Try it** | Run something and look at the result. |
| **If you finish early** | Optional. Skip it if you're short of time. |

**Time boxes matter.** Each step has a time box. When it runs out, the trainer shares the answer so everyone moves on together. Pasting the shared answer is never a failure: run the check, then read the code until it makes sense.

**Checks.** Every Build step ends with a check command. A red check says what's still missing. `make check` shows your progress for the whole day.

**Lab numbers.** The step numbers (1.0.4, 1.3.2 and so on) match the `TODO(lab1.0)`, `TODO(lab1.3)` markers in the code. Lab 1.0 is this morning's small site directory. Lab 1.1, the Python drills, is optional practice at the end of this workbook.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 20 min | The story, the setup check |
| 1. Pydantic on its own | 35 min | A model, its errors, rules, a validator, JSON in and out |
| 2. FastAPI, one step at a time | 55 min | A first endpoint, a test, path and query parameters, a POST, `Depends` |
| *Break* | 15 min | |
| 3. The inspection endpoint | 85 min | The real app: validators, priority, a stable ID, the endpoint, Swagger |
| *Lunch* | 60 min | |
| 4. Async Python | 40 min | Run work side by side, with timeouts |
| 5. Errors, logs and the work-order service | 65 min | One error format, traceable requests, safe retries |
| *Break* | 15 min | |
| 6. Photo uploads | 30 min | A safe upload |
| 7. Show it works | 30 min | Your demo, and what comes tomorrow |
| *Bonus* | if you finish early | Stream a voice question over a WebSocket |
| *Optional practice* | at home | Python drills (Lab 1.1) |

---

## Part 0: Get ready (20 min)

### The story

A field technician stands at a radio-site rack in front of a **Motorola SLR 5500 repeater**. It shows a fan alarm, and the transmit power is low. They open an app on their phone and send an **inspection**: which site, which unit, what they see, how bad it looks. Sometimes they add a photo of the rack, or ask a question out loud.

Over five days we build the service behind that app, the **Field Diagnosis Assistant**. Today is its front door: the API that receives the inspection.

We get there in two moves. This morning you learn the tools on something small: a directory of radio sites. Then you open the real app and find that you already know most of it.

The repeater and its manuals are real. Everything else is made up: the operator (Northwind Radio Systems), the sites, the serial numbers, the people.

### Step 0.1 · Check your setup · Try it · 10 min

From the repo root:

```bash
bash scripts/check-setup.sh
```

The last line should be:

```text
All good. You're ready for Day 1.
```

Then go to today's folder and run every test:

```bash
cd classes/1-fastapi-pydantic/start
make setup      # installs the packages (once)
make check      # runs every test and shows your progress
```

You should see red, and that's expected. Nothing is built yet:

```text
=================== 71 failed, 10 passed, 5 skipped in 2.80s ===================
  ✘ Lab 1.0   0/16 passing   (16 to go)
  · Lab 1.1   1/13 passing   (optional practice)
  ✘ Lab 1.2   0/7 passing   (7 to go)
  ✘ Lab 1.3   3/15 passing   (12 to go)
  ✘ Lab 1.4   2/14 passing   (12 to go)
  ✘ Lab 1.5   0/8 passing   (8 to go)
  · Lab 1.5 bonus 0/4 passing   (optional practice)
```

**What's a test?** A small function that runs your code and checks the result with `assert`. If the check is false, the test fails and says why. The tests are already written for you; you never need to edit them. Each red line above is something you'll build today.

**Stuck?**

| You see | Do this |
| --- | --- |
| `this terminal is not in the Dev Container` | F1 → **Dev Containers: Reopen in Container**, then use a terminal in that window |
| `Docker daemon not reachable from the Dev Container` | Start Docker Desktop, then F1 → **Dev Containers: Rebuild Container**. Today's labs work without it |
| `port 8000 is in use in the Dev Container` | Stop the other `make run` (Ctrl+C in its terminal), or run the API later with `make run PORT=8001` |

### Step 0.2 · Find your way around · Try it · 5 min

Open these in VS Code. You'll work in all of them today:

| Folder | What's in it |
| --- | --- |
| `basics/` | This morning's small site directory (Parts 1 and 2) |
| `app/models/` | The real app: the shapes of the data, what comes in and what goes out |
| `app/api/` | The real app's endpoints |
| `app/services/` | The rules, and the calls to other systems |
| `drills/` | Small async exercises (Part 4), and the optional Python drills |
| `tests/` | The checks. You never need to edit them. |

Search the whole folder for `TODO(lab1.` (Ctrl+Shift+F, or Cmd+Shift+F on a Mac). Every place you'll write code is marked like that. Until you finish a TODO, its test stays red.

---

## Part 1: Pydantic on its own (35 min)

**By the end of this part you can:** describe data as a Python class, let Pydantic check and convert it, read a validation error, add rules and a validator, and turn a model into JSON and back. No web server yet.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.0.1 | Your first model | Type along | 7 |
| 1.0.2 | Break it and read the error | Try it | 5 |
| 1.0.3 | Add rules | Build | 8 |
| 1.0.4 | Your first validator | Build | 6 |
| 1.0.5 | Out to JSON and back | Try it | 4 |
| | Learn it, questions and catching up | | 5 |
<!-- /steps -->

### Learn it: data that checks itself

**Type hints.** In Python you can label a variable or a field with its type:

| You write | It means |
| --- | --- |
| `name: str` | text |
| `height: int` | a whole number |
| `online: bool = True` | true or false, and `True` if nobody says otherwise |
| `notes: str \| None = None` | text, or `None` (nothing). `None` if nobody says otherwise |
| `tags: list[str]` | a list of texts |
| `counts: dict[str, int]` | a dictionary from text to numbers |
| `region: Literal["north", "south"]` | only these exact values |

Here is the catch: **Python itself never checks type hints.** They are labels for you, your editor and your tools. `height: int = "tall"` runs without a complaint.

**Pydantic** is the library that does check them. You write a class that extends `BaseModel`, with typed fields. When you create an object, Pydantic checks every field, converts what it safely can, and refuses the rest.

Make a scratch file for trying things out: `scratch.py`, in the `start` folder. Type this in it:

```python
from pydantic import BaseModel


class Repeater(BaseModel):
    serial: str
    power_w: int
    enabled: bool = True


r = Repeater(serial="524TQK0042", power_w="45")
print(r)
print(r.power_w + 5)
```

Run it:

```bash
uv run python scratch.py
```

```text
serial='524TQK0042' power_w=45 enabled=True
50
```

The text `"45"` became the number `45`, because the field says `int`. And `enabled` got its default.

Now add one more line at the bottom, and run it again. Before you do, guess what happens:

```python
Repeater(power_w="lots")
```

Python prints a traceback first. The part that matters is at the bottom (shown here without the "further information" links):

```text
pydantic_core._pydantic_core.ValidationError: 2 validation errors for Repeater
serial
  Field required [type=missing, input_value={'power_w': 'lots'}, input_type=dict]
power_w
  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='lots', input_type=str]
```

Read an error in three parts:

- **Which field:** `serial`, then `power_w`. Pydantic reports *every* problem at once, not just the first.
- **What's wrong:** `Field required`, `Input should be a valid integer`.
- **What it got:** `input_value='lots'`.

You'll read errors like this all day. In the API, the same three parts come back to the caller as JSON.

### Build it: a Site model

File: `basics/models.py`. Your progress: `make lab N=0` (Parts 1 and 2 together).

### Step 1.0.1 · Your first model · Type along · 7 min

**Goal:** a `Site` model with six fields.

| Field | Type | Notes |
| --- | --- | --- |
| `site_id` | text | like `SITE-0042` |
| `name` | text | like `Hilltop North` |
| `region` | text | like `north` |
| `mast_height_m` | whole number | metres |
| `online` | true or false | `True` unless we're told |
| `notes` | text or nothing | `None` unless we're told |

**Where:** the class `Site` in `basics/models.py`, where it says `# your fields go here`.

**Start from this:**

```python
class Site(BaseModel):
    """One radio site: a mast, a cabinet, and a repeater inside it."""

    site_id: str
    ...
```

**Check:** `uv run pytest -m lab1_0 -k site_fields` → `2 passed`

`-m lab1_0` picks this lab's tests; `-k site_fields` picks the ones whose name contains `site_fields`.

### Step 1.0.2 · Break it and read the error · Try it · 5 min

Replace what's in `scratch.py` with this, and run it (`uv run python scratch.py`):

```python
from basics.models import Site

print(Site(site_id="SITE-0042", name="Hilltop North", region="north", mast_height_m=35))
print(Site(site_id="hello", name="?", region="middle", mast_height_m=-3))
Site(site_id="SITE-0042", name="Hilltop North", region="north", mast_height_m="tall")
```

```text
site_id='SITE-0042' name='Hilltop North' region='north' mast_height_m=35 online=True notes=None
site_id='hello' name='?' region='middle' mast_height_m=-3 online=True notes=None
pydantic_core._pydantic_core.ValidationError: 1 validation error for Site
mast_height_m
  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='tall', input_type=str]
```

(The traceback is trimmed here too: look at the bottom of yours.)

Look at the second line. `"hello"` is text, `"middle"` is text and `-3` is a whole number, so the types are happy. But none of it makes sense. Types alone aren't enough: we need **rules**. That's the next step.

### Step 1.0.3 · Add rules · Build · 8 min

**Goal:** `Site` refuses nonsense.

- `site_id` must look like `SITE-` and four digits.
- `region` is one of `north`, `south`, `east` or `west`.
- `mast_height_m` is more than 0 and at most 150.

**Where:** the same fields in `basics/models.py`. The imports you need are already at the top of the file.

**Start from this:**

```python
site_id: str = Field(...)                 # a pattern
name: str
region: ...                               # only four values
mast_height_m: int = Field(...)           # more than 0, at most 150
```

**Check:** `uv run pytest -m lab1_0 -k site_rules` → `4 passed`

Then run your scratch file again. The second line now fails, with three errors:

```text
pydantic_core._pydantic_core.ValidationError: 3 validation errors for Site
site_id
  String should match pattern '^SITE-\d{4}$' [type=string_pattern_mismatch, input_value='hello', input_type=str]
region
  Input should be 'north', 'south', 'east' or 'west' [type=literal_error, input_value='middle', input_type=str]
mast_height_m
  Input should be greater than 0 [type=greater_than, input_value=-3, input_type=int]
```

**Hints**

1. `Field(pattern=r"^SITE-\d{4}$")` is a pattern rule. `^` is the start, `\d{4}` is four digits, `$` is the end. The `r` before the quote keeps the backslash as it is.
2. `Literal["north", "south", "east", "west"]` allows only those values.
3. `Field(gt=0, le=150)`: `gt` is "greater than", `le` is "less than or equal".

### Step 1.0.4 · Your first validator · Build · 6 min

**Goal:** technicians type in a hurry. Tidy every name: trim it, squeeze repeated spaces into one, and use Title Case. `"  hilltop   NORTH "` becomes `"Hilltop North"`.

Some rules don't fit in a type, so Pydantic lets you add a **validator**: a method that runs after the type checks. It gets the value, and returns the value to keep, or raises `ValueError` to refuse it.

The lines that start with `@` are **decorators**. A decorator wraps the function below it, or registers it somewhere. Here, `@field_validator("name")` tells Pydantic "run this for the `name` field", and `@classmethod` says the method belongs to the class, not to one object. You'll see decorators all day: every FastAPI endpoint has one.

**Where:** inside `Site`, where it says `# your validator goes here`.

**Start from this:**

```python
@field_validator("name")
@classmethod
def _tidy_name(cls, value: str) -> str:
    return ...                  # trimmed, single spaces, Title Case
```

**Check:** `uv run pytest -m lab1_0 -k tidy_name` → `1 passed`

**Hints**

1. `"  a   b ".split()` gives `['a', 'b']`: it splits on any run of spaces and drops the ends.
2. `" ".join([...])` glues a list back together with one space between the parts.
3. `"hilltop NORTH".title()` gives `"Hilltop North"`. Chain them: `" ".join(value.split()).title()`.

### Step 1.0.5 · Out to JSON and back · Try it · 4 min

APIs speak JSON. A model goes out to JSON and comes back from JSON in one call. Put this in `scratch.py` and run it:

```python
from basics.models import Site

site = Site(site_id="SITE-0042", name="  hilltop   NORTH ", region="north", mast_height_m=35)
print(site.name)
print(site.model_dump())          # a Python dict
print(site.model_dump_json())     # a JSON string

text = '{"site_id": "SITE-0107", "name": "Harbour View", "region": "south", "mast_height_m": 28}'
print(Site.model_validate_json(text))   # JSON text in, a checked Site out
```

```text
Hilltop North
{'site_id': 'SITE-0042', 'name': 'Hilltop North', 'region': 'north', 'mast_height_m': 35, 'online': True, 'notes': None}
{"site_id":"SITE-0042","name":"Hilltop North","region":"north","mast_height_m":35,"online":true,"notes":null}
site_id='SITE-0107' name='Harbour View' region='south' mast_height_m=28 online=True notes=None
```

Notice `True` and `None` in Python become `true` and `null` in JSON.

Keep this picture in mind for Part 2. For every request, FastAPI does `model_validate_json` on the body you send. For every response, it does `model_dump_json` on what you return. You never write either call yourself.

### Further reading (datatweets.com)

- [Request bodies with Pydantic](https://datatweets.com/courses/fastapi/request-bodies-and-pydantic/lesson-1-request-bodies-with-pydantic/)
- [Field validation and constraints](https://datatweets.com/courses/fastapi/request-bodies-and-pydantic/lesson-2-field-validation-and-constraints/)
- [Introduction to object-oriented programming](https://datatweets.com/courses/python/python-advanced/lesson-1-introduction-to-object-oriented-programming/) (classes, if they're new to you in Python)
- [Decorators](https://datatweets.com/courses/python/python-advanced/lesson-6-decorators-and-metaprogramming/)

---

## Part 2: FastAPI, one step at a time (55 min)

**By the end of this part you can:** run an API and use its docs, test it without a server, read path and query parameters, accept a JSON body, answer with the right status code, and hand an endpoint what it needs with `Depends`.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.0.6 | Hello, API | Type along | 7 |
| 1.0.7 | Test it without a server | Type along | 5 |
| 1.0.8 | One site: a path parameter | Build | 8 |
| 1.0.9 | A list: query parameters | Build | 8 |
| 1.0.10 | Create: a JSON body | Build | 10 |
| 1.0.11 | Depends: hand the endpoint its store | Type along | 10 |
| | Learn it, questions and catching up | | 7 |
<!-- /steps -->

### Learn it: HTTP, FastAPI and where data comes from

**HTTP in one minute.** A client (the phone app, a browser, a test) sends a **request** to a server: a **method** (`GET` to read, `POST` to create), a **path** (`/sites/SITE-0042`), sometimes a **query string** (`?region=north`), some **headers** (extra information, like `Content-Type: application/json`) and often a **body** (JSON). The server answers with a **status code** and usually a JSON body.

The status codes you'll meet today:

| Code | Means |
| --- | --- |
| `200 OK` | Here's what you asked for |
| `201 Created` | I made the thing you sent |
| `404 Not Found` | There's nothing at that path, or no such item |
| `409 Conflict` | That clashes with something that already exists |
| `413` | The file is too big |
| `415` | I don't accept that kind of file |
| `422 Unprocessable Entity` | Your request is well formed, but some fields are wrong |
| `500` | Something broke on our side |
| `503` | A system I depend on is down, so try again later |

**FastAPI** is a Python web framework. You write a normal function and put a decorator above it, like `@app.get("/sites")`. The decorator registers the function: "when a `GET` arrives for `/sites`, call this". The function returns ordinary Python data (a dict, a list, a model) and FastAPI turns it into JSON.

FastAPI reads your function's **parameters and their types** to decide where each value comes from:

| In your function | FastAPI takes it from | Example |
| --- | --- | --- |
| A name that's also in the path, `{site_id}` | the path | `/sites/SITE-0042` |
| Any other simple type (`str`, `int`, `bool`) | the query string | `/sites?region=north&limit=2` |
| A Pydantic model | the JSON body | `POST /sites` with `{"site_id": ...}` |
| `Depends(some_function)` | whatever `some_function` returns | the store, a client, settings |

It checks every value with Pydantic before your function runs. Bad input never reaches your code: FastAPI answers `422` for you. And every app gets interactive docs for free: **Swagger UI** at `/docs`, built from your functions and models.

**If you know ASP.NET Core**, most of today maps to something you already use:

| ASP.NET Core | FastAPI and Pydantic |
| --- | --- |
| Minimal API `app.MapGet("/x", handler)` or a controller action | `@app.get("/x")` on a function, or `@router.get(...)` |
| `[FromRoute]`, `[FromQuery]`, `[FromBody]` | Decided by the parameter: in the path, a simple type, or a model |
| A DTO class with `[Required]`, `[RegularExpression]`, `[Range]` | A Pydantic model with typed fields and `Field(...)` rules |
| `[ApiController]` returns 400 on invalid input | FastAPI returns **422** on invalid input |
| `return NotFound()` | `raise HTTPException(status_code=404, ...)` |
| Swashbuckle or NSwag for Swagger | Built in, at `/docs` and `/openapi.json` |
| Constructor injection with `IServiceCollection` | `Depends(...)` in the function's parameters |
| `WebApplicationFactory` in tests | `TestClient(app)` |
| `app.Use(...)` middleware | `@app.middleware("http")` |
| `IOptions<T>` and `appsettings.json` | A `pydantic-settings` class read from environment variables |
| `HttpClient` plus Polly | `httpx.AsyncClient` plus tenacity |
| `async Task<T>` and `await` | `async def` and `await` (same idea, one thread by default) |
| `ProblemDetails` | The same shape, which we build in Part 5 |

That's the only comparison table in the workbook. From here on we just write Python.

### Build it: the site directory API

File: `basics/api.py`. It already has the app's imports and a small in-memory "database", `SITES`: four sites in a dict, keyed by site id. Your progress: `make lab N=0`.

### Step 1.0.6 · Hello, API · Type along · 7 min

**Goal:** a first endpoint. `GET /health` answers `{"status": "ok"}`.

**Where:** `basics/api.py`, at `# Step 1.0.6`.

```python
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

Start the app on its own port (the real app uses 8000 later):

```bash
uv run fastapi dev basics/api.py --port 8002
```

```text
 🐍 Using import string: basics.api:app
 🌐 Server started at http://127.0.0.1:8002
    Documentation at http://127.0.0.1:8002/docs
```

Open three pages in your browser:

1. <http://localhost:8002/health> gives `{"status":"ok"}`. A browser address bar always sends a `GET`.
2. <http://localhost:8002/docs> is Swagger. Open `GET /health`, click **Try it out**, then **Execute**.
3. <http://localhost:8002/openapi.json> is the description Swagger is built from. Other teams generate their clients from it.

Leave the server running. `fastapi dev` reloads by itself every time you save.

**Check:** `uv run pytest -m lab1_0 -k health` → `1 passed`

### Step 1.0.7 · Test it without a server · Type along · 5 min

Clicking in Swagger is fine once. A **test** checks the same thing every time, in a fraction of a second. `TestClient` sends requests straight to your app: no server, no port, no browser.

**Where:** `basics/test_my_api.py`. The client is already made. Replace the `raise NotImplementedError(...)` in `test_health` with the test body:

```python
def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

`assert` checks that something is true. If it isn't, the test fails and shows both sides.

**Check:** `uv run pytest basics/test_my_api.py` → `1 passed`

Now change `200` to `201`, run it again, and read the red output: pytest shows what it got and what you expected. Change it back.

### Step 1.0.8 · One site: a path parameter · Build · 8 min

**Goal:** `GET /sites/SITE-0042` returns that site. An unknown id, like `SITE-9999`, gets a `404` with the detail `Site SITE-9999 not found`.

**Where:** `basics/api.py`, at `# Step 1.0.8`.

**Start from this:**

```python
@app.get("/sites/{site_id}")
def get_site(site_id: str) -> Site:
    if ...:                                   # not in SITES?
        raise HTTPException(status_code=404, detail=...)
    return ...
```

`{site_id}` in the path and `site_id` in the function have the same name, so FastAPI fills one from the other. `-> Site` says what comes back: FastAPI checks it and turns it into JSON. To answer with an error, you **raise** `HTTPException`; FastAPI turns it into the response.

**Check:** `uv run pytest -m lab1_0 -k get_site` → `2 passed`

**Try it:** open <http://localhost:8002/sites/SITE-0107> and <http://localhost:8002/sites/SITE-9999>.

```text
{"site_id":"SITE-0107","name":"Harbour View","region":"south","mast_height_m":28,"online":false,"notes":"Fan alarm since the storm."}
{"detail":"Site SITE-9999 not found"}
```

**Hints**

1. `site_id not in SITES` is true when the dict has no such key.
2. An f-string puts a value inside text: `f"Site {site_id} not found"`.
3. `SITES[site_id]` gives the site. Return it as it is.

### Step 1.0.9 · A list: query parameters · Build · 8 min

**Goal:** `GET /sites` lists the sites. Two optional query parameters: `region` keeps only that region, and `limit` (default 10) keeps at most that many.

**Where:** `basics/api.py`, at `# Step 1.0.9`.

**Start from this:**

```python
@app.get("/sites")
def list_sites(region: str | None = None, limit: int = 10) -> list[Site]:
    sites = [...]                             # every site, or only the region's
    return ...                                # at most `limit` of them
```

`region` and `limit` aren't in the path, and they're simple types, so they come from the query string. A default value makes a parameter optional.

**Check:** `uv run pytest -m lab1_0 -k list_sites` → `2 passed`

**Try it:** <http://localhost:8002/sites?region=north&limit=1>, then <http://localhost:8002/sites?limit=abc>.

```text
[{"site_id":"SITE-0042","name":"Hilltop North","region":"north","mast_height_m":35,"online":true,"notes":null}]
{"detail":[{"type":"int_parsing","loc":["query","limit"],"msg":"Input should be a valid integer, unable to parse string as an integer","input":"abc"}]}
```

That second one is a `422`, and you didn't write a single `if`. It's the same three parts as in Part 1: `loc` says where (in the query, the `limit` parameter), `msg` says what, and `input` says what it got.

**Hints**

1. `SITES.values()` gives every site. Loop over it in a list comprehension: `[site for site in SITES.values() if ...]`.
2. The filter: `region is None or site.region == region`. No region means keep everything.
3. `sites[:limit]` keeps the first `limit` items. It's fine when there are fewer.

### Step 1.0.10 · Create: a JSON body · Build · 10 min

**Goal:** `POST /sites` adds a site and answers `201` with the site. If the id is already taken, answer `409` with the detail `Site SITE-0042 already exists`.

**Where:** `basics/api.py`, at `# Step 1.0.10`.

**Start from this:**

```python
@app.post("/sites", status_code=201)
def create_site(site: Site) -> Site:
    ...                                       # taken? 409
    ...                                       # store it
    return site
```

`site: Site` is a Pydantic model, so FastAPI reads it from the JSON body and checks it. Your rules and your validator from Part 1 all run, before this function does.

**Check:** `uv run pytest -m lab1_0 -k create_site` → `3 passed`

**Try it in Swagger:** open `POST /sites`, **Try it out**, and send:

```json
{"site_id": "SITE-0500", "name": "lake   side", "region": "west", "mast_height_m": 30}
```

You get `201`, and the name comes back as `"Lake Side"`: your validator ran. Execute it again: `409`. Then change the id, set `"region": "middle"` and `"mast_height_m": "tall"`, and read the `422`:

```text
{"detail":[{"type":"literal_error","loc":["body","region"],"msg":"Input should be 'north', 'south', 'east' or 'west'","input":"middle",...},{"type":"int_parsing","loc":["body","mast_height_m"],"msg":"Input should be a valid integer, unable to parse string as an integer","input":"tall"}]}
```

This time `loc` starts with `body`.

**Hints**

1. `if site.site_id in SITES:` then `raise HTTPException(status_code=409, detail=...)`.
2. `SITES[site.site_id] = site` stores it.
3. The `201` is already on the decorator: `status_code=201`. Without it, FastAPI answers `200`.

### Step 1.0.11 · Depends: hand the endpoint its store · Type along · 10 min

Right now every endpoint reaches out and grabs the global `SITES`. A test can't give it a different store, and later, when the store is a real database, every endpoint would need changing.

**Dependency injection** fixes that. The endpoint *asks* for what it needs, and FastAPI hands it over:

```python
def get_store() -> dict[str, Site]:
    return SITES


@app.get("/sites/{site_id}")
def get_site(site_id: str, store: Annotated[dict[str, Site], Depends(get_store)]) -> Site:
    if site_id not in store:
        ...
```

`Annotated[dict[str, Site], Depends(get_store)]` reads: "a `dict[str, Site]`, and to get it, call `get_store`".

**Where:** `basics/api.py`. First, in `get_store`, replace the `raise` line with `return SITES`. Then add the `store` parameter to all three endpoints, and use `store` instead of `SITES` inside them. In `list_sites`, put `store` first: Python wants parameters without a default before the ones with a default.

The payoff is in testing. A test can swap the dependency:

```python
app.dependency_overrides[get_store] = lambda: {}     # an empty store, just for this test
```

**Check:** `uv run pytest -m lab1_0 -k store` → `1 passed`, then `make lab N=0` → `✔ Lab 1.0   16/16 passing`

When you're done, stop the server with Ctrl+C. You now know every idea the real app is built on.

### If you finish early

- **The route-order trap.** Add `GET /sites/count`, returning `{"count": len(SITES)}`, *below* `get_site`. Open <http://localhost:8002/sites/count>. You get `{"detail":"Site count not found"}`: FastAPI tries routes in order, and `/sites/{site_id}` matched first, with `site_id="count"`. Move it above `get_site` and try again.
- **More tests.** In `basics/test_my_api.py`, add a test that `GET /sites/SITE-9999` is a `404`.
- **A bounded limit.** `limit: Annotated[int, Query(ge=1, le=50)] = 10` refuses `?limit=0` and `?limit=500` with a `422`. Import `Query` from `fastapi`.

### Further reading (datatweets.com)

- [What FastAPI is](https://datatweets.com/courses/fastapi/getting-started-with-fastapi/lesson-1-what-fastapi-is/)
- [Your first API](https://datatweets.com/courses/fastapi/getting-started-with-fastapi/lesson-2-your-first-api/)
- [Path parameters](https://datatweets.com/courses/fastapi/getting-started-with-fastapi/lesson-3-path-parameters/)
- [Query parameters](https://datatweets.com/courses/fastapi/getting-started-with-fastapi/lesson-4-query-parameters/)
- [Guided project: a read-only task manager API](https://datatweets.com/courses/fastapi/getting-started-with-fastapi/lesson-5-guided-project-read-only-task-manager/) (the same ideas on another example)
- [Status codes and response types](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-1-status-codes-and-response-types/)
- [Handling errors](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-2-handling-errors/)
- [Dependency injection](https://datatweets.com/courses/fastapi/dependencies-and-structure/lesson-1-dependency-injection/)
- [Testing with pytest](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-1-testing-with-pytest/)

---

## Part 3: The inspection endpoint (85 min)

**By the end of this part you can:** read the real app's models and endpoint, and build its `POST /api/v1/inspections` yourself.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.3.1 | Clean up the symptoms | Build | 8 |
| 1.3.2 | Reject times in the future | Build | 6 |
| 1.3.3 | Compute the priority | Build | 8 |
| 1.3.4 | A stable inspection ID | Build | 4 |
| 1.3.5 | The endpoint | Build | 25 |
| 1.3.6 | Try it in Swagger | Try it | 12 |
| | Learn it, questions and catching up | | 22 |
<!-- /steps -->

### Learn it: you already know this

Open `app/models/inspection.py` and `app/api/inspections.py`. They're bigger than your site directory, but they're built from the same pieces. Read them with this map:

| In the real app | What it is | You met it in |
| --- | --- | --- |
| `class InspectionRequest(CamelModel)` | A Pydantic model, like `Site` | 1.0.1 |
| `SiteId = Annotated[str, StringConstraints(pattern=...)]` | A pattern rule with a name, so many fields can reuse it | 1.0.3 |
| `class Severity(StrEnum)` | Like your `Literal[...]` region: only the listed values pass, and they're plain strings in JSON | 1.0.3 |
| `@field_validator("symptoms")` | A validator, like `_tidy_name`, on a list | 1.0.4 |
| `@router.post("", status_code=201)` | Like `@app.post`. A **router** is a group of endpoints with a shared path prefix (`/api/v1/inspections`); `app/main.py` adds it to the app with `include_router` | 1.0.10 |
| `body: InspectionRequest` and `-> InspectionResponse` | The JSON body in, the model out | 1.0.10 |
| `Depends(get_acl_client)` | Like `Depends(get_store)`. Tests swap in a fake work-order service | 1.0.11 |

Four things are new:

**A model inside a model.** `InspectionRequest` has an `equipment` field that is itself a model, `Equipment`. Pydantic checks the whole tree, and an error says exactly where: `equipment.serialNumber`.

**camelCase on the wire.** The models extend `CamelModel`. Python code says `site_id`; the JSON says `siteId`. Pydantic translates both ways, so the phone app gets the names it expects.

**A header.** `Header(alias="Idempotency-Key")` reads one request header into a parameter.

**`async def` and `await`.** The endpoint is `async def`, and it `await`s the work-order service, because that's a call over the network. Part 4 explains what that means. For now: when you call something `async`, put `await` in front of it.

Two words for this part:

- **The ACL** (anti-corruption layer). A work order is created in another system, owned by a different team. The ACL is the one place in our code that talks to that system and translates its language. Today it's a built-in fake inside your app, so you don't need to run anything else.
- **Idempotency.** Phones lose signal. If the app sends the same inspection twice, we must not open two work orders. So the app sends an `Idempotency-Key` header, and the same key must always give the same result.

**Python you'll use in this part.** Try any of these in a Python shell: run `uv run python`, type a line, and press Enter to see its value (`exit()` to leave).

```python
" ".join("  fan   alarm ".split())            # 'fan alarm': trim and squeeze spaces
seen = set(); seen.add("fan"); "fan" in seen  # True: a set answers "have I seen it?" fast
any(w in "smoke from the PA" for w in ["smoke", "sparking"])   # True: is any of them in there?
["P1", "P2", "P3", "P4"].index("P3")          # 2: the position in the list
["P1", "P2", "P3", "P4"][-1]                  # 'P4': -1 counts from the end
```

### Build it: Lab 1.3, the intake API

Files: `app/models/inspection.py`, `app/services/triage.py`, `app/api/inspections.py`. Your progress: `make lab N=3`.

### Step 1.3.1 · Clean up the symptoms · Build · 8 min

**Goal:** tidy each symptom (trim it, squeeze repeated spaces into one) and drop repeats, ignoring case, keeping the first one. Then make every request use it.

**Where:** two TODOs in `app/models/inspection.py`: the function `clean_symptoms`, then the validator `_clean_symptoms`.

**Start from this:**

```python
cleaned: list[str] = []
seen: set[str] = set()        # lowercase versions you already kept
for text in symptoms:
    tidy = ...                # trimmed, single spaces
    ...                       # keep it if it isn't empty and isn't a repeat
return cleaned
```

**Check:** `uv run pytest -m lab1_3 -k symptoms` → `2 passed`

**Hints**

1. `" ".join(text.split())` trims and squeezes spaces in one go. Try it on `"  fan   alarm "`.
2. Skip `tidy` if it's empty or if `tidy.lower()` is already in `seen`. Otherwise add it to both.
3. Don't forget the second TODO: the validator just returns `clean_symptoms(value)`. Without it, the function passes but the test `InspectionRequest kept the raw symptoms` fails.

### Step 1.3.2 · Reject times in the future · Build · 6 min

**Goal:** a device with a wrong clock can send a time in the future. Reject it with a clear message. Allow 2 minutes of drift (`CLOCK_SKEW`).

**Where:** `ensure_not_in_future`, then the validator `_not_in_future`.

**Start from this:**

```python
current = ...                 # now, or the "now" a test passes in
if ...:                       # later than current + CLOCK_SKEW?
    raise ValueError("...")   # say what's wrong and what to check
return observed_at
```

**Check:** `uv run pytest -k future` → `2 passed`

**Hints**

1. `current = now or datetime.now(UTC)`: the tests pass in a fixed `now`, the app doesn't.
2. Compare with `current + CLOCK_SKEW`. A message like `"observedAt is in the future. Check the device clock."` helps the technician.
3. `datetime.now()` without `UTC` gives "can't compare offset-naive and offset-aware datetimes". Use `datetime.now(UTC)`.

### Step 1.3.3 · Compute the priority · Build · 8 min

**Goal:** severity gives a starting priority (`critical` is P1, `low` is P4). If any symptom mentions a danger word (smoke, burning, sparking), move up one level. Never above P1.

**Where:** `compute_priority` in `app/services/triage.py`. Read `BASE_PRIORITY`, `DANGER_WORDS` and `PRIORITY_ORDER` above it first.

**Start from this:**

```python
priority = ...                # from the table
mentions_danger = ...         # True if any symptom contains any danger word
if mentions_danger:
    ...                       # one step towards P1 in PRIORITY_ORDER
return priority
```

**Check:** `uv run pytest -k compute_priority` → `3 passed`

**Hints**

1. `BASE_PRIORITY[severity]` gives the starting priority.
2. `any(word in s.lower() for s in symptoms for word in DANGER_WORDS)` checks every word in every symptom.
3. `PRIORITY_ORDER.index(priority)` gives the position. One level up is `index - 1`, and `max(index - 1, 0)` stops at P1. (Why the `max`? `-1` in Python means "the last item", which is P4.)

### Step 1.3.4 · A stable inspection ID · Build · 4 min

**Goal:** the same idempotency key always gives the same ID. No key gives a random ID.

**Where:** `make_inspection_id` in `app/services/triage.py`.

**Check:** `uv run pytest -k make_inspection_id` → `1 passed`

**Hints**

1. `uuid.uuid5(INSPECTION_ID_NAMESPACE, key)` always gives the same UUID for the same key.
2. No key? `uuid.uuid4()` gives a random one.

### Step 1.3.5 · The endpoint · Build · 25 min

This is the goal of the morning. It's the same job as your `create_site`, with more to do in the middle.

**Goal:** register the inspection. Give it an ID and a priority, open a work order with the work-order service, and send back an `InspectionResponse`.

**Where:** `create_inspection` in `app/api/inspections.py`. Read its parameters first: `body`, `acl`, `correlation_id` and `idempotency_key` are all handed to you.

**Start from this:**

```python
# 1. the id and the priority, from your functions in triage.py
inspection_id = ...
priority = ...

# 2. register a work order with the work-order service (the `acl` dependency)
work_order = await acl.create_work_order(
    WorkOrderCreate(...),          # which fields? open app/models/inspection.py
    correlation_id=...,
    idempotency_key=...,           # the client's key, or our id if there wasn't one
)

# 3. what we send back
return InspectionResponse(...)
```

Build it one piece at a time. After each piece, run the check and watch the error change.

**Check:** `make lab N=3` → `✔ Lab 1.3   15/15 passing`

**Hints**

1. Pieces 1 and 2: `make_inspection_id(idempotency_key)` and `compute_priority(body.severity, body.symptoms)` are your functions from Steps 1.3.3 and 1.3.4. `WorkOrderCreate` has five fields: `inspection_id`, `site_id`, `equipment_serial`, `priority` and `summary`. The serial is inside the equipment: `body.equipment.serial_number`. `build_summary(body)` makes the summary.
2. The key: `idempotency_key or str(inspection_id)`. `or` gives the right-hand side when the left is `None`. So even a client without keys can't open two work orders by retrying.
3. `InspectionResponse` takes `inspection_id`, `status="registered"`, `priority`, `work_order_id=work_order.work_order_id`, `received_at=datetime.now(UTC)` and `correlation_id`.

**Common errors:**

- `'coroutine' object has no attribute 'work_order_id'`: you forgot the `await`. `create_work_order` is `async`, so without `await` you get a promise of a result, not the result.
- `'InspectionRequest' object has no attribute 'serial_number'`: the serial is one level down, in `body.equipment`.

### Step 1.3.6 · Try it in Swagger · Try it · 12 min

```bash
make run
```

Open <http://localhost:8000/docs>, find `POST /api/v1/inspections`, click **Try it out**, and paste the sample inspection from `../../../data/samples/inspection-valid.json`:

```json
{
  "siteId": "SITE-0042",
  "technicianId": "TECH-0007",
  "equipment": {"model": "SLR5500", "serialNumber": "524TQK0042", "firmwareVersion": "R02.07.00"},
  "symptoms": ["Fan alarm", "Tx power low"],
  "severity": "high",
  "observedAt": "2026-11-20T08:15:00Z",
  "notes": "Alarm started after storm."
}
```

You get `201`, with your priority and a work-order number (yours differ):

```json
{"inspectionId":"84fc6623-...","status":"registered","priority":"P2","workOrderId":"WO-408274","receivedAt":"...","correlationId":"..."}
```

Now break it, one thing at a time, and read each 422:

1. `"severity": "urgent"`
2. `"serialNumber": "NW-123"`
3. `"symptoms": []`
4. An `observedAt` a day in the future
5. Add `"smoke from the PA module"` to the symptoms with `"severity": "medium"`. The priority should go from P3 to P2.

The 422 body today is FastAPI's default, `{"detail": [...]}`. In Part 5 you turn it into a cleaner format.

Keep `make run` going: it reloads when you save.

Compare this page with your site directory's `/docs`. Same kind of page, same kind of `422`. The real app is your morning, grown up.

### Further reading (datatweets.com)

- [Nested and complex models](https://datatweets.com/courses/fastapi/request-bodies-and-pydantic/lesson-3-nested-and-complex-models/)
- [Response models](https://datatweets.com/courses/fastapi/request-bodies-and-pydantic/lesson-4-response-models/)
- [Headers, cookies and forms](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-3-headers-cookies-forms/)
- [Bigger applications with routers](https://datatweets.com/courses/fastapi/dependencies-and-structure/lesson-3-bigger-applications-with-routers/)
- [Reusable and sub-dependencies](https://datatweets.com/courses/fastapi/dependencies-and-structure/lesson-2-reusable-and-sub-dependencies/)

---

## Part 4: Async Python (40 min)

**By the end of this part you can:** explain what `await` does, run several waits at once, give up in time, and keep slow code from freezing the app.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.2.1 | Run many fetches at once | Build | 7 |
| 1.2.2 | Give up after a timeout | Build | 6 |
| 1.2.3 | Move blocking work off the event loop | Build | 4 |
| 1.2.4 | Limit how many run at once | Type along | 7 |
| | Learn it, questions and catching up | | 16 |
<!-- /steps -->

### Learn it: waiting without blocking

Most of what our API does is **waiting**: for the work-order service, a database, a model. While one request waits, the server could be serving others. You already wrote one `await` in Step 1.3.5. Now let's see what it does.

Python does that with **async**. An `async def` function can pause at every `await` and let other work run in the meantime. One **event loop** switches between all the paused functions. That's why one Python process can handle many requests at once.

```python
import asyncio

async def fetch(name: str) -> str:
    await asyncio.sleep(1)          # waiting, not blocking: others can run
    return name

async def main():
    # one after the other: about 3 seconds
    a = await fetch("a"); b = await fetch("b"); c = await fetch("c")
    # all at once: about 1 second
    results = await asyncio.gather(fetch("a"), fetch("b"), fetch("c"))
    print(results)                  # ['a', 'b', 'c'], in the order you asked

asyncio.run(main())
```

Three rules:

1. **`await` everything that is `async`.** Calling an async function without `await` gives you a coroutine object, not the result.
2. **Never block the event loop.** A slow function that isn't async (heavy CPU work, some libraries) freezes *every* request. Run it on a worker thread with `asyncio.to_thread(...)`.
3. **Give up in time.** A call that never answers shouldn't hold a request forever. `asyncio.timeout(seconds)` cancels the wait.

### Build it: Lab 1.2, async drills

File: `drills/async_drills.py`. Your progress: `make lab N=2`.

### Step 1.2.1 · Run many fetches at once · Build · 7 min

**Goal:** fetch every site's status at the same time, and return the results in the same order as `site_ids`.

**Where:** `fetch_all`.

**Check:** `uv run pytest -k fetch_all` → `2 passed`

**Hints**

1. Make one coroutine per site: `fetch_site_status(site, delay) for site in site_ids`.
2. `asyncio.gather` wants them as separate arguments, so put `*` in front: `gather(*(...))`.
3. `await` it, and return `list(...)`. A `for` loop with `await` inside gets the right values but fails the timing test, because it fetches one at a time.

### Step 1.2.2 · Give up after a timeout · Build · 6 min

**Goal:** return the site's status, or `None` if it takes longer than `timeout` seconds.

**Where:** `fetch_with_timeout`.

**Start from this:**

```python
try:
    async with ...:            # the time limit
        return await ...       # the fetch
except ...:                    # what asyncio raises when time is up
    return None
```

**Check:** `uv run pytest -k fetch_with_timeout` → `2 passed`

**Hints**

1. `async with asyncio.timeout(timeout):` with the `await` inside the block.
2. When time runs out, you get a `TimeoutError`.

### Step 1.2.3 · Move blocking work off the event loop · Build · 4 min

**Goal:** run a blocking function on a worker thread and await the result.

**Where:** `run_blocking`. It's one line.

**Check:** `uv run pytest -k run_blocking` → `2 passed`

**Hints**

1. `asyncio.to_thread(func, *args)` runs `func(*args)` on a thread.
2. Pass the function and its arguments separately. `asyncio.to_thread(func(*args))` calls the function first, on the event loop, and the test catches it.

### Step 1.2.4 · Limit how many run at once · Type along · 7 min

**Goal:** run many jobs, but never more than `limit` at the same time, because the other side can't take more.

**Where:** `bounded_gather`. We write it together.

**The shape:**

```python
semaphore = asyncio.Semaphore(limit)     # a counter of free slots

async def run_one(job):
    async with semaphore:                # wait for a slot, give it back at the end
        return ...

return list(await asyncio.gather(...))
```

**Check:** `uv run pytest -k bounded_gather` → `1 passed`

**Done?** `make lab N=2` → `✔ Lab 1.2   7/7 passing`

### Further reading (datatweets.com)

- [async and concurrency in FastAPI](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-1-async-and-concurrency/)

---

## Part 5: Errors, logs and the work-order service (65 min)

**By the end of this part you can:** give every error one clear shape, follow one request through the logs, and call another system so that a failure never creates a duplicate.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.4.1 | Pick a safe correlation ID | Build | 4 |
| 1.4.2 | The correlation-ID middleware | Paste | 5 |
| 1.4.3 | Field paths for errors | Paste | 4 |
| 1.4.4 | Validation errors as ProblemDetails | Build | 7 |
| 1.4.5 | Unexpected errors as a safe 500 | Build | 4 |
| 1.4.6 | Retry only when it's safe | Type along | 9 |
| 1.4.7 | One POST, and what each answer means | Build | 7 |
| 1.4.8 | Trace one request | Try it | 6 |
| | Learn it, questions and catching up | | 19 |
<!-- /steps -->

### Learn it: services that are easy to support

Your API will be called by another team's app. They need three things from you.

**1. One error format.** Every error should look the same, so the client handles errors in one place. We use **ProblemDetails** (RFC 9457), a standard JSON shape:

```json
{
  "type": "https://fielddx.example/problems/validation-error",
  "title": "Your request has invalid fields",
  "status": 422,
  "detail": "1 field failed validation",
  "instance": "/api/v1/inspections",
  "correlationId": "trace-me-1",
  "errors": [{"field": "severity", "message": "Input should be 'low', 'medium', 'high' or 'critical'"}]
}
```

This morning you raised `HTTPException` and FastAPI turned it into a response. An **exception handler** is how you choose that response yourself, for any kind of exception. You register one for validation errors and one for anything unexpected. An unexpected error becomes a safe `500`: the stack trace goes to *your* log, never to the caller.

**2. A way to trace one request.** A **correlation ID** is one ID that follows a request through every log line, in every system. If the caller sends `X-Correlation-ID`, we reuse it; if not, we make one. We send it back in the response, so support can ask "what was your correlation ID?" and find the request.

That job belongs in **middleware**: code that runs around every request, before and after the endpoint.

```python
import time

@app.middleware("http")
async def timing(request, call_next):
    started = time.perf_counter()        # on the way in
    response = await call_next(request)  # the endpoint runs here
    response.headers["X-Took-Ms"] = f"{(time.perf_counter() - started) * 1000:.0f}"
    return response                      # on the way out
```

**3. Calls that fail safely.** Our app calls the work-order service over HTTP with `httpx`. Networks fail, so:

- **Timeouts:** never wait forever (we wait 2 seconds).
- **Retries:** retry only what might work next time: a timeout, or a `502`, `503` or `504`. Never retry a `400` or a `404`; they'll fail again.
- **Backoff:** wait a little longer before each retry, so a busy service gets room to recover.
- **Idempotency:** a retried POST must not create a second work order. Every attempt sends the same `Idempotency-Key`, and the service returns the work order it already made.

### Build it: Lab 1.4, contracts and the work-order service

Files: `app/middleware.py`, `app/errors.py`, `app/services/acl_client.py`. Your progress: `make lab N=4`.

### Step 1.4.1 · Pick a safe correlation ID · Build · 4 min

**Goal:** reuse the caller's correlation ID if it looks safe (1 to 64 letters, digits or dashes), otherwise make a new one.

**Where:** `resolve_correlation_id` in `app/middleware.py`.

**Check:** `uv run pytest -k resolve_correlation_id` → `1 passed`

**Hints**

1. A missing header arrives as `None`. Check that the value isn't empty first.
2. `VALID_CORRELATION_ID.fullmatch(header_value)` is the safety check.
3. Otherwise `return str(uuid.uuid4())`.

### Step 1.4.2 · The correlation-ID middleware · Paste · 5 min

The trainer shares this code. Paste it over the TODO in `correlation_id_middleware`, run the check, then read it together: what happens before `call_next`, what happens after, and why there's a `finally`.

**Check:** `uv run pytest -k "correlation and not retry"` → `4 passed`

### Step 1.4.3 · Field paths for errors · Paste · 4 min

Pydantic says where a field failed as a tuple: `("body", "equipment", "serial_number")`. The client wants `"equipment.serialNumber"`, the names it sent. The trainer shares the code for `field_path` in `app/errors.py`. Paste it and run the check.

**Check:** `uv run pytest -k field_path` → `1 passed`

### Step 1.4.4 · Validation errors as ProblemDetails · Build · 7 min

**Goal:** turn a validation error into a 422 ProblemDetails with an `errors` list, and register the handler.

**Where:** `handle_validation_error`, then `register_error_handlers`, in `app/errors.py`. Read `handle_app_error` just above it first: yours looks very similar.

**Start from this:**

```python
errors = [FieldError(field=..., message=...) for err in exc.errors()]
count = len(errors)
problem = build_problem(
    request, status=422,
    type_slug=..., title=...,          # ValidationFailedError has both
    detail=...,                        # "1 field failed validation", "2 fields failed ..."
    errors=errors,
)
return problem_response(request, problem)
```

**Check:** `uv run pytest -k problem_details` → `2 passed`

**Hints**

1. Each `err` is a dict with `"loc"` and `"msg"`. Use `field_path(err["loc"])` for the field.
2. `ValidationFailedError.type_slug` and `ValidationFailedError.title` give the type and title.
3. Add the "s" only when the count isn't 1. Then register the handler in `register_error_handlers`: `app.add_exception_handler(RequestValidationError, handle_validation_error)`.

### Step 1.4.5 · Unexpected errors as a safe 500 · Build · 4 min

**Goal:** log any unexpected error with its stack trace, and return a 500 ProblemDetails that tells the caller to quote the correlation ID.

**Where:** `handle_unexpected_error`, then the second line in `register_error_handlers` (and delete the `pass`).

**Check:** `uv run pytest -k unexpected` → `1 passed`

**Hints**

1. `logger.exception("Unhandled error")` writes the message and the stack trace to the log.
2. Then the same `build_problem(...)` as 1.4.4, with `status=500` and `AppError.type_slug` and `AppError.title`. Never put `str(exc)` in the body.
3. Register it: `app.add_exception_handler(Exception, handle_unexpected_error)`.

### Step 1.4.6 · Retry only when it's safe · Type along · 9 min

**Goal:** retry the work-order call on timeouts and 502, 503 or 504, with growing waits, up to 3 tries. When the tries run out, give up with our own 503.

**Where:** `create_work_order` in `app/services/acl_client.py`. We write it together with **tenacity**, a retry library.

**The pieces:**

| Piece | Meaning |
| --- | --- |
| `stop=stop_after_attempt(self._max_attempts)` | 3 tries in total |
| `wait=wait_exponential_jitter(...)` | wait longer each time, plus a little randomness |
| `retry=retry_if_exception_type(RETRYABLE_ERRORS)` | only timeouts and 502/503/504 |
| `before_sleep=log_retry` | one log line per retry |
| `raise give_up(...) from exc` | our own 503 when the tries run out |

**Check:** the retry tests pass after the next step.

### Step 1.4.7 · One POST, and what each answer means · Build · 7 min

**Goal:** make one POST to the work-order service, with the idempotency and correlation headers, and turn its answer into something our code understands.

**Where:** `_post_work_order` in `app/services/acl_client.py`.

**Start from this:**

```python
response = await self._http.post(
    WORK_ORDERS_PATH,
    json=...,                          # the request as camelCase JSON
    headers={...},                     # both headers
)
# 502/503/504 -> RetryableStatusError   (worth another try)
# 404         -> UnknownSiteError       (the site doesn't exist)
# other error -> raise_for_status()     (our bug)
return WorkOrder.model_validate(response.json())
```

**Check:** `uv run pytest -k acl_client` → `5 passed`

**Hints**

1. `req.model_dump(mode="json")` gives camelCase JSON, because `WorkOrderCreate` is a `CamelModel`.
2. The headers: `{IDEMPOTENCY_HEADER: idempotency_key, CORRELATION_HEADER: correlation_id}`.
3. Check `RETRYABLE_STATUS` and `404` *before* `response.raise_for_status()`, otherwise you never reach them.

**Done?** `make lab N=4` → `✔ Lab 1.4   14/14 passing`

### Step 1.4.8 · Trace one request · Try it · 6 min

With `make run` going, send an inspection with a bad severity and your own correlation ID:

```bash
curl -s -i -X POST localhost:8000/api/v1/inspections \
  -H "Content-Type: application/json" -H "X-Correlation-ID: trace-me-1" \
  -d '{"siteId": "SITE-0042", "technicianId": "TECH-0007",
       "equipment": {"model": "SLR5500", "serialNumber": "524TQK0042", "firmwareVersion": "R02.07.00"},
       "symptoms": ["Fan alarm"], "severity": "urgent", "observedAt": "2026-11-20T08:15:00Z"}'
```

The answer is now ProblemDetails, with your ID in the header and the body:

```text
HTTP/1.1 422 Unprocessable Entity
x-correlation-id: trace-me-1
{"type":"https://fielddx.example/problems/validation-error","title":"Your request has invalid fields","status":422,"detail":"1 field failed validation","instance":"/api/v1/inspections","correlationId":"trace-me-1","errors":[{"field":"severity","message":"Input should be 'low', 'medium', 'high' or 'critical'"}]}
```

Find the same ID in your `make run` terminal:

```text
{"ts": "...", "level": "INFO", "logger": "app.middleware", "correlationId": "trace-me-1", "msg": "request handled", "method": "POST", "path": "/api/v1/inspections", "status": 422, "durationMs": 3.1}
```

Then prove that a retry is safe. Send the **valid** sample twice with the same idempotency key:

```bash
for i in 1 2; do
  curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
    -H "Idempotency-Key: demo-key-1" -d @../../../data/samples/inspection-valid.json; echo
done
```

Both answers have the same `inspectionId` and the same `workOrderId`. One work order, not two.

### Further reading (datatweets.com)

- [Handling errors](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-2-handling-errors/)
- [Middleware and CORS](https://datatweets.com/courses/fastapi/dependencies-and-structure/lesson-4-middleware-and-cors/)
- [Configuration and secrets](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-2-configuration-and-secrets/)

---

## Part 6: Photo uploads (30 min)

**By the end of this part you can:** accept a file upload safely: with a size limit, and by checking what the file really is.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.5.1 | Check the magic bytes | Build | 5 |
| 1.5.2 | The upload endpoint | Build | 10 |
| 1.5.4 | Send a photo, and a fake one | Try it | 5 |
| | Learn it, questions and catching up | | 10 |
<!-- /steps -->

### Learn it: files are claims

**File uploads.** A photo arrives as `multipart/form-data`, the same format a web form uses for a file. FastAPI gives you an `UploadFile`. Two rules:

- **Limit the size.** Read in chunks and stop as soon as it's too big (413). Never read an unknown upload in one go.
- **Check the real type.** The file name and the `Content-Type` are just claims; anyone can name a file `rack.png`. The first bytes of a file, its **magic bytes**, say what it really is. A PNG starts with `\x89PNG`, a JPEG with `\xff\xd8\xff`.

```python
data = open("../../../data/samples/rack-photo.png", "rb").read()
data[:8]                            # b'\x89PNG\r\n\x1a\n'
```

### Build it: Lab 1.5, image upload

Files: `app/services/media.py`, `app/api/media.py`. Your progress: `make lab N=5`.

### Step 1.5.1 · Check the magic bytes · Build · 5 min

**Goal:** return `"image/png"` or `"image/jpeg"` from the first bytes, or `None` for anything else.

**Where:** `sniff_image_type` in `app/services/media.py`.

**Check:** `uv run pytest -k sniff` → `2 passed`

**Hints**

1. `bytes` has `.startswith()`, just like `str`.
2. Compare with `PNG_MAGIC` and `JPEG_MAGIC`, defined above the function.

### Step 1.5.2 · The upload endpoint · Build · 10 min

**Goal:** read the upload with a size limit, check its real type, and describe the image.

**Where:** `upload_image` in `app/api/media.py`.

**Start from this:**

```python
data = await ...                  # read, with the size limit from settings
content_type = ...                # from the magic bytes
if ...:                           # not PNG or JPEG
    raise ...                     # the 415 error
return await ...                  # describe the image
```

**Check:** `uv run pytest -k upload` → `6 passed`, then `make lab N=5` → `✔ Lab 1.5   8/8 passing`

**Hints**

1. `await read_limited(file, settings.max_image_bytes)` reads in chunks and raises the 413 for you.
2. If `sniff_image_type(data)` returns `None`, raise `UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")`.
3. `return await describe_image(inspection_id, data, content_type)`.

### Step 1.5.4 · Send a photo, and a fake one · Try it · 5 min

With `make run` going, in a second terminal:

```bash
curl -s -F "file=@../../../data/samples/rack-photo.png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

```json
{"imageId":"...","inspectionId":"07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43","contentType":"image/png","sizeBytes":86471,"sha256":"9ace589e...","width":320,"height":180}
```

Now a file that only *pretends* to be a PNG:

```bash
curl -s -F "file=@../../../data/samples/not-really-a-png.png;type=image/png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

The name and the type said PNG. The bytes didn't: `415`, `"Only PNG and JPEG images are accepted."`

### Further reading (datatweets.com)

- [Working with files](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-4-working-with-files/)

---

## Part 7: Show it works (30 min)

### Step 7.1 · Everything green · Try it · 5 min

```bash
make check
```

Every lab should have a tick. A dot means optional:

```text
  ✔ Lab 1.0   16/16 passing
  · Lab 1.1   1/13 passing   (optional practice)
  ✔ Lab 1.2   7/7 passing
  ✔ Lab 1.3   15/15 passing
  ✔ Lab 1.4   14/14 passing
  ✔ Lab 1.5   8/8 passing
  · Lab 1.5 bonus 0/4 passing   (optional practice)
```

Missing a tick? Ask the trainer for the answers you skipped, paste them, and run it again.

### Step 7.2 · Your demo · Try it · about 3 min each

On your own laptop, show the room:

1. A valid inspection in Swagger: `201`, with a priority and a work order.
2. A useful `422`: break one field and read the error out loud.
3. The same idempotency key twice: the same work order.
4. A photo upload, and the fake PNG that gets a `415`.

### What you built today

- A small site directory: your own models, endpoints and first test.
- An API that accepts an inspection and rejects bad input with clear, consistent errors.
- Business rules (priority, a stable ID) as plain functions that are easy to test.
- A call to another system that times out, retries safely, and never duplicates a work order.
- One correlation ID through every log line.
- A safe photo upload.

**Tomorrow:** the knowledge behind the answers. You turn old work orders and the SLR 5500 manuals into a searchable index, with embeddings and a vector database.

### Words you met today

type hint · Pydantic model · validation · `ValidationError` · decorator · validator · API · endpoint · HTTP method · status code · path parameter · query parameter · request body · JSON · 404 · 409 · 422 · `HTTPException` · Swagger / OpenAPI · test · `assert` · `TestClient` · dependency (`Depends`) · router · async / await · event loop · coroutine · timeout · middleware · exception handler · ProblemDetails · correlation ID · retry · backoff · idempotency key · multipart upload · magic bytes

Most of them have an entry in the course glossary: [`reference/glossary.md`](../../reference/glossary.md).

---

## Bonus: stream a voice question (Lab 1.5)

**Not in the timed day.** It's here if you finish early, or for home. Nothing later depends on it: Day 4, which uses voice, starts from finished code.

### Learn it: a connection that stays open

**WebSockets.** HTTP is one request and one response. A **WebSocket** is a connection that stays open, and both sides can send messages whenever they like. That's what we need to stream a voice question as it's recorded.

Our audio protocol:

```text
phone:  binary chunk (audio)        ->  server: {"type": "ack", "seq": 1, ...}
phone:  binary chunk (audio)        ->  server: {"type": "ack", "seq": 2, ...}
phone:  {"type": "end"}             ->  server: {"type": "complete", ...}, then closes
```

The audio is **PCM16**: raw samples, 2 bytes each, 16,000 per second. So one second of audio is 32,000 bytes. On Day 4 these clips go to a speech model.

### Step 1.5.3 · The audio WebSocket loop · Build · about 20 min

**Goal:** accept the connection, then handle messages until the phone says "end" or disconnects.

**Where:** `audio_stream` in `app/api/media.py`.

**The shape:**

```python
await websocket.accept()
buffer = AudioBuffer()
while True:
    message = await websocket.receive()
    # a disconnect      -> stop
    # binary (audio)    -> check the limits, add it to the buffer, send an AudioAck
    # text "end"        -> send the complete message, close normally (1000)
    # anything else     -> send an error, close (1003)
```

**Check:** `uv run pytest -k audio` → `4 passed`

**Hints**

1. A disconnect is `message["type"] == "websocket.disconnect"`. Just `return`.
2. Audio is in `message.get("bytes")`, text in `message.get("text")`. Check the limits *before* you add the chunk to the buffer.
3. The helpers are ready in the same file: `send_message(...)` for an ack or the final message, `close_with_error(...)` for both kinds of error.

**Done?** `make lab N=5` → `✔ Lab 1.5 bonus 4/4 passing`

**Try it.** With `make run` going, stream a voice question:

```bash
uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm
```

```text
Sending 291658 bytes (9.11 s) to ws://localhost:8000/ws/v1/inspections/.../audio
  <- {"type":"ack","seq":1,"bytesReceived":16000}
  ...
  <- {"type":"ack","seq":19,"bytesReceived":291658}
  <- {"type":"complete","totalBytes":291658,"durationSeconds":9.11,"sha256":"93485678..."}
```

One ack per chunk, then `complete`.

### Further reading (datatweets.com)

- [WebSockets](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-4-websockets/)

---

## Optional practice: Python drills (Lab 1.1)

**Not in the timed day.** Do these at home, or when you finish a part early, to get faster with everyday Python. They use the same file and tests as always: `make lab N=1` shows your progress. The trainer shares the answers if you ask.

### Learn it: five tools

You'll use these all week. Try each one in a Python shell (`uv run python`):

```python
# 1. Split text and unpack the parts into names
prefix, number = "SITE-0042".split("-")       # "SITE", "0042"

# 2. A tuple: several values in one, returned together
def min_max(values):
    return min(values), max(values)
low, high = min_max([3, 9, 4])                  # 3, 9

# 3. A list comprehension: loop, filter and transform in one line
words = ["  Fan ", "", "Tx power low  "]
clean = [w.strip().lower() for w in words if w.strip()]   # ['fan', 'tx power low']

# 4. Counting things
from collections import Counter
dict(Counter(["FAN_FAIL", "REF_LOSS", "FAN_FAIL"]))        # {'FAN_FAIL': 2, 'REF_LOSS': 1}

# 5. Raising an error with a helpful message
def check_site(site):
    if not site.startswith("SITE-"):
        raise ValueError(f"Expected SITE-nnnn, got {site!r}")   # !r adds the quotes
```

Two details catch everyone once:

- `strip()` with the brackets calls the method. `strip` without them is the method itself, not its result.
- `dict.fromkeys(items)` keeps the first of each item, in order. A `set` removes repeats too, but loses the order.

### Build it: the drills

File: `drills/python_drills.py`. Your progress: `make lab N=1`.

### Step 1.1.1 · Parse a firmware version · Build

**Goal:** turn `"R02.07.00"` into the tuple `(2, 7, 0)`. Anything else, like `"R02.07"` or `"02.07.00"`, raises `ValueError`.

**Where:** `parse_firmware`, the first TODO.

**Start from this:**

```python
text = version.strip()
# 1. it must start with "R"
# 2. drop the "R" and split on "."
# 3. there must be exactly 3 parts, otherwise raise ValueError
# 4. turn each part into an int and return the three of them
```

**Check:** `uv run pytest -k parse_firmware` → `5 passed`

**Hints**

1. `text.startswith("R")` checks the start. `text.removeprefix("R")` drops it if it's there.
2. `.split(".")` gives a list of strings. Check `len(parts) != 3`, and raise `ValueError(f"Expected Rxx.yy.zz, got {version!r}")`.
3. `int("07")` is `7`, and `int("x")` raises `ValueError` by itself. `return major, minor, patch` returns a tuple.

### Step 1.1.2 · Tidy the symptom list · Build

**Goal:** trim and lowercase each symptom, drop the blank ones, and drop repeats while keeping the order.

**Where:** `normalize_symptoms`.

**Start from this:**

```python
cleaned = [...]                 # a comprehension: trim, lowercase, skip blanks
return ...                      # drop repeats, keep the order
```

**Check:** `uv run pytest -k normalize` → `1 passed`

**Hints**

1. Start with `[text.strip().lower() for text in raw]`. What's still wrong?
2. Add `if text.strip()` at the end of the comprehension to skip blanks.
3. `list(dict.fromkeys(cleaned))` drops repeats and keeps the order.

### Step 1.1.3 · Count by severity · Build

**Goal:** given a list of inspections (dictionaries), count how many there are of each severity. Return a plain `dict`.

**Where:** `count_by_severity`.

**Check:** `uv run pytest -k count_by_severity` → `2 passed`

**Hints**

1. `Counter(...)` counts anything you can loop over. Give it the severities, not the whole dictionaries.
2. `item["severity"] for item in inspections` can go straight inside `Counter( )`.
3. The test checks for a plain `dict`, so wrap the result: `dict(Counter(...))`.

### Steps 1.1.4 to 1.1.6

These three are in the same file. Do them in any order.

| Step | Goal | Check |
| --- | --- | --- |
| 1.1.4 Is this unit legacy? | A property on a dataclass: `True` if the firmware major is below 2. Reuse `parse_firmware`. | `uv run pytest -k equipment` → `2 passed` |
| 1.1.5 Load a site config safely | Read a JSON file. Turn a missing file or bad JSON into `SiteConfigError`, keeping the original error with `raise ... from exc`. | `uv run pytest -k load_site_config` → `2 passed` |
| 1.1.6 Top N | Sort `(name, count)` pairs by count, high to low, then by name A to Z; keep the first `n`. | `uv run pytest -k top_n` → `1 passed` |

**Hints for 1.1.6:** `sorted(pairs, key=...)` can sort by a tuple; `-count` sorts high to low; `[:n]` keeps the first `n`.

**Done?** `make lab N=1` → `✔ Lab 1.1   13/13 passing`

### Further reading (datatweets.com)

- [Python dictionary comprehensions](https://datatweets.com/tutorials/python-dictionary-comprehensions/)
- [Context managers](https://datatweets.com/courses/python/python-advanced/lesson-9-context-managers-and-resource-management/) (the `with` blocks you'll see in Part 6)
