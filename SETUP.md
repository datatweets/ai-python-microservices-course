# Setup

> **At a glance:** get a working environment once, before your first class. Plan 20–30 minutes.
> **Recommended:** Option A, the Dev Container. **Fallback:** Option B, Python 3.12 and `uv` on your own machine.
> **Finish with:** `bash scripts/check-setup.sh` showing only ✔ lines.

## Why this matters

Each class is one day. A broken install costs you the morning. The setup check finds most problems in seconds, so run it at home and contact the trainer early if something stays red.

## Option A: Dev Container (recommended)

A **Dev Container** is a Docker container that VS Code opens your folder inside. It comes with Python 3.12, `uv`, `make`, the Docker CLI and the right VS Code extensions. Everyone gets the same setup, whatever their laptop runs.

**You need:**

- Docker Desktop (macOS or Windows), or Docker Engine (Linux). On Windows, enable WSL 2 first (`wsl --install`).
- VS Code with the **Dev Containers** extension (`ms-vscode-remote.remote-containers`).
- At least 6 GB of memory for Docker, and about 30 GB of free disk for all five classes.

**Steps:**

1. Start Docker Desktop and wait until it says it's running.
2. Clone the repo and open it in VS Code:

   ```bash
   git clone <course-repo-url> ai-python-microservices-course
   code ai-python-microservices-course
   ```

3. When VS Code asks, choose **Reopen in Container**. (Or press F1 and run **Dev Containers: Reopen in Container**.)
4. Wait for the first build. It builds a small image from `.devcontainer/Dockerfile`, installs `uv`, and runs `uv sync` in every class's `start/` folder. The last line in the log is `Done. Next: bash scripts/check-setup.sh`.
5. Open a terminal in VS Code (Terminal → New Terminal). It runs inside the container. Run the check below.

**Good to know:**

- The container uses your laptop's Docker ("Docker outside of Docker"). So `make acl-up` inside the container starts the mock C# ACL on your laptop.
- That's why the container sets `FIELDASSIST_ACL_BASE_URL=http://host.docker.internal:8080`. `host.docker.internal` is the container's name for your laptop. You don't need to change anything.
- Ports 8000 (our API) and 8080 (the mock ACL) are forwarded. Open <http://localhost:8000/docs> in your normal browser.

## Option B: local Python with uv

Use this if Docker isn't allowed on your machine, or for the pre-work only. On Windows, work inside WSL 2 (Ubuntu).

1. Install `uv`, the Python project tool. Open a new terminal afterward.

   ```bash
   curl -LsSf https://astral.sh/uv/0.13.10/install.sh | sh
   ```

2. Let `uv` install Python 3.12. It doesn't touch your system Python.

   ```bash
   uv python install 3.12
   ```

3. Make sure `make` exists: `make --version`. On macOS, run `xcode-select --install` if it's missing. On Ubuntu, run `sudo apt-get install -y make`.
4. Install the Class 1 project:

   ```bash
   cd classes/1-fastapi-pydantic/start
   make setup
   ```

For the mock C# ACL you still need either Docker (`make acl-up`) or the .NET 10 SDK:

```bash
cd mock-acl && dotnet run --urls http://localhost:8080
```

Using `dotnet run` instead of Docker? Start it with `dotnet run --urls http://localhost:8080` in `mock-acl/`; its terminal is the log; Ctrl+C stops it.

### No `make`? (Windows without WSL)

The Dev Container (Option A) has `make`, so use it if you can. Without it, every `make` command is a short `uv` or `docker compose` command you can type yourself. Run them in the class's `start/` folder; they work the same in PowerShell.

| `make …` | Type this instead |
| --- | --- |
| `make setup` | `uv sync` |
| `make run` | `uv run fastapi dev app/main.py --host 0.0.0.0 --port 8000` |
| `make check` | `uv run pytest` (Classes 4 and 5: `uv run pytest -m "not webrtc"`) |
| `make lab N=3` (in Class 1) | `uv run pytest -m lab1_3` (the marker is `lab<class>_<lab>`) |
| `make lint` | `uv run ruff check .` then `uv run ruff format --check .` |
| `make acl-up` | `docker compose -f ../../../docker-compose.yml up -d --build mock-acl` |
| `make db-up` (Class 2 on) | `docker compose -f ../../../docker-compose.yml up -d --wait pgvector` |
| `make index` (Class 2 on) | `uv run python -m app.ingest.build --embedder precomputed` |
| `make redis-up` (Class 4 on) | `docker compose -f ../../../docker-compose.yml up -d --wait redis` |

Any other target: open the class's `Makefile`; the line under `name: ## …` is the command it runs. A port variable goes in front in PowerShell like this: `$env:PG_PORT=55432; docker compose -f ../../../docker-compose.yml up -d --wait pgvector`.

## Check your setup

From the repo root (in the Dev Container terminal for Option A):

```bash
bash scripts/check-setup.sh        # Class 1 (the default)
bash scripts/check-setup.sh 4      # before Class 4: any class number, 1 to 5
```

With a class number, the script checks what that class needs and installs its `start/` folder: Class 2 on also looks at port 5432 (Postgres), Class 4 on at the Redis your app will use (`FIELDASSIST_REDIS_URL`, from your environment or `start/.env`; `localhost:6379` by default), which must be free or Redis 8. For Class 5 an old Redis there is only a warning (`!`): its tests start their own Redis 8. On a ready machine you'll see something like this for Class 1. Your versions will differ; the Dev Container installs uv 0.13.10. The second port line says `is free` when the mock ACL isn't running.

```text
Checking your setup for AI-Enabled Python Microservices ...

  ✔ uv 0.8.4
  ✔ Python 3.12.9
  ✔ make
  ✔ Docker CLI 29.8.0
  ✔ Docker daemon is running
  ✔ port 8000 is free (our Python API)
  ✔ port 8080 is used by the mock C# ACL (that's fine)
  ✔ classes/1-fastapi-pydantic/start installs (uv sync)

All good. You're ready for Class 1.
```

Each ✘ line prints a `fix:` line under it. Do that, then run the script again. The script changes nothing except running `uv sync` in that class's project. The last line names the class: `All good. You're ready for Class 4.`

Then confirm the Class 1 project runs its smoke tests:

```bash
cd classes/1-fastapi-pydantic/start
uv run pytest tests/test_smoke.py
```

```text
tests/test_smoke.py ....                                                 [100%]

============================== 4 passed in 0.02s ===============================
```

## Start the mock C# ACL

The **mock ACL** is a small ASP.NET Core app that plays the company's work-order system. Class 1 uses it from Lab 1.4 on. Run these in a class's `start/` folder:

```bash
make acl-up       # build and start it in Docker on http://localhost:8080
curl -s localhost:8080/acl/v1/health
make acl-logs     # watch its one-line request log (Ctrl+C to stop watching)
make acl-down     # stop it at the end of the day
```

Using `dotnet run` instead of Docker? Start it with `dotnet run --urls http://localhost:8080` in `mock-acl/`; its terminal is the log; Ctrl+C stops it.

The health check answers `{"status":"ok"}`. The first `make acl-up` builds the image, which can take a few minutes. After that it starts in about a second.

Our API uses a built-in **fake** ACL by default, so the labs work without the mock. To call the real mock instead, set `FIELDASSIST_ACL_MODE=http`. The easiest way is a `.env` file in the `start/` folder:

```bash
cp .env.example .env      # then set FIELDASSIST_ACL_MODE=http in .env
```

`.env.example` explains every `FIELDASSIST_*` setting. Environment variables win over `.env`.

## Class 2: the knowledge database

From Class 2 on you need Postgres with the **pgvector** extension. It runs in Docker, from the same `docker-compose.yml`. Run these in a class's `start/` folder:

```bash
make db-up        # start Postgres + pgvector on localhost:5432 and wait until it's healthy
make db-psql      # a SQL prompt in the "knowledge" database (\q to leave)
make db-down      # stop it at the end of the day (the data stays in a Docker volume)
```

The user, password and database are all `course` / `course` / `knowledge`, so the default URL is `postgresql://course:course@localhost:5432/knowledge`.

**In the Dev Container,** `localhost` is the container itself, not your laptop. So the Dev Container already sets `FIELDASSIST_DATABASE_URL=postgresql://course:course@host.docker.internal:5432/knowledge` (and the same for Redis) for you. There's nothing to do. If `echo $FIELDASSIST_DATABASE_URL` prints nothing, run **Dev Containers: Rebuild Container**.

Note: a variable set in the environment beats the same line in `.env`. Inside the Dev Container, change the URL with `export FIELDASSIST_DATABASE_URL=...` in your terminal, not in `.env`.

The tests don't need this: they start their own throwaway database with Testcontainers, and the Dev Container already sets `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` for them.

**Port 5432 already in use?** `make db-up` then fails with `Bind for 0.0.0.0:5432 failed: port is already allocated`. Another Postgres is running on your laptop, often a local install or another project's container. Stop it for the day (for example `docker ps` to find the container, then `docker stop <name>`), and run `make db-up` again. Or move ours: `PG_PORT=55432 make db-up` (see [Ports in use](#ports-in-use)).

Class 2 makes no paid API calls by default: the Gemini vectors for the manuals and a cache of query vectors ship in `data/embeddings/`. Live embedding calls happen only with `FIELDASSIST_EMBEDDING_PROVIDER=gemini` and a key (see below).

## Class 4: Redis (the answer cache)

Class 4 adds **Redis 8**, a cache for `/diagnose` answers. It runs in Docker, from the same `docker-compose.yml`. Run these in the class's `start/` folder:

```bash
make redis-up     # start Redis 8 on localhost:6379 and wait until it's healthy
make redis-cli    # a Redis prompt (try: FT.INFO fielddx-cache-idx), `exit` to leave
make redis-down   # stop it (cached answers are lost: that's fine, it's only a cache)
```

Our Redis keeps nothing on disk (`docker-compose.yml` starts it with `--save "" --appendonly no`), so after `make redis-down` it starts empty. A cache needs no backup: every answer can be made again.

The default URL is `redis://localhost:6379/0` (`FIELDASSIST_REDIS_URL`). **In the Dev Container,** it's already set to `redis://host.docker.internal:6379/0`, like the database URL. Change it with `export FIELDASSIST_REDIS_URL=...` in your terminal, not in `.env`: the environment wins.

**Redis is optional for the app.** If it's down or unreachable, `/diagnose` still answers, with the header `X-Cache: bypass`. The log says `Cache off (X-Cache: bypass): Redis not reachable (ConnectionError) at redis://...; use make redis-up.` once, and `curl -s localhost:8000/health/ready` shows `"cache":"fail: Redis not reachable (ConnectionError), use make redis-up"` (still 200: the cache is optional).

**It must be Redis 8.** The cache uses the Redis Query Engine (`FT.CREATE`), which older versions don't have. A local Redis 7 (for example from Homebrew) on port 6379 wins over ours without a sound. The app checks the version at startup: the log says `Cache off (X-Cache: bypass): Redis 7.2.5 lacks vector search at redis://localhost:6379/0; use make redis-up.`, and `/health/ready` shows `"cache":"fail: Redis 7.2.5 lacks vector search, use make redis-up"`. `make demo-cache` and `make cache-invalidate` print the same reason. Stop the old one (`brew services stop redis`), or move ours: `REDIS_PORT=6380 make redis-up` (see [Ports in use](#ports-in-use)).

The tests don't use this Redis: they start their own throwaway `redis:8.2` with Testcontainers, and skip those tests without Docker.

## Fake or live Gemini (Classes 2–4)

Classes 2, 3 and 4 call Google's Gemini models. Every lab runs in **fake mode** by default: answers are recorded or made up deterministically, nothing goes over the network, and no key is needed. Class 1 doesn't use Gemini at all.

To try live answers, when your trainer says your company allows it:

1. Get an API key from your trainer (or from Google AI Studio, if your company approves it).
2. Put it in the `.env` file of the class's `start/` folder, never in code:

   ```bash
   FIELDASSIST_LLM_PROVIDER=gemini
   FIELDASSIST_GOOGLE_API_KEY=your-key-here
   ```

3. Restart the API (`make run`).

> **Never commit your key.** `.env` is listed in `.gitignore`, so `git status` shouldn't show it. If it ever does, stop and ask the trainer. Never paste company data into a lab: send only the course's synthetic data.

## Corporate proxy and TLS inspection

Many company networks send traffic through a **proxy**, and some open and re-sign encrypted (TLS) traffic. Both break tools in ways that look unrelated. Your IT team should give you two things: the proxy address, and the company's **root certificate** (a public file, often ending in `.crt`). Here's what to do with them, in plain words.

**1. Tell Docker about the proxy.** In Docker Desktop: Settings → Resources → Proxies. On Linux, IT can set it for the Docker service. Install the root certificate in your laptop's certificate store, then restart Docker.

**2. Let local traffic skip the proxy.** Calls between our API, the mock ACL, Postgres and Redis must *not* go to the proxy. Set this in your shell and, for the Dev Container, under `"remoteEnv"` in `.devcontainer/devcontainer.json`:

```bash
NO_PROXY=localhost,127.0.0.1,host.docker.internal,mock-acl,pgvector,redis
```

The last three names are the services in `docker-compose.yml`. Also add the same list as `noProxy` in `~/.docker/config.json` if IT set a proxy there.

**3. Trust the root certificate inside the Dev Container.** Save the file in the repo, for example as `.devcontainer/certs/company-root-ca.crt`. Then, in the container terminal:

```bash
sudo cp .devcontainer/certs/company-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
export UV_NATIVE_TLS=true
```

`SSL_CERT_FILE` points Python and `uv` at the system's certificate list. `UV_NATIVE_TLS` tells `uv` to use it when downloading packages. Put the two `export` lines in `~/.bashrc` (or in `"remoteEnv"`) so they survive a restart.

**4. From Class 2 on,** the app loads the operating system's certificate store when it starts, so the Gemini and Pinecone libraries trust your company certificate too. If a live Gemini call still fails with a certificate error, tell the trainer. Fake mode always works.

## Ports in use

Our API uses port 8000 and the mock ACL uses 8080. If another program already has one of them, move ours instead.

- **API:** `make run PORT=8001`, then open <http://localhost:8001/docs>. Use the same port in your curl commands.
- **Mock ACL:** `ACL_PORT=8081 make acl-up` (with `dotnet run`, use `--urls http://localhost:8081`). Then tell our API where it is with `FIELDASSIST_ACL_BASE_URL`: `http://localhost:8081` outside the Dev Container, or `http://host.docker.internal:8081` inside it. Put the line in `start/.env`, or in front of the command: `FIELDASSIST_ACL_MODE=http FIELDASSIST_ACL_BASE_URL=http://localhost:8081 make run`.

- **Postgres (Class 2 on):** `PG_PORT=55432 make db-up`, then set `FIELDASSIST_DATABASE_URL=postgresql://course:course@localhost:55432/knowledge` in `.env` (inside the Dev Container: `export FIELDASSIST_DATABASE_URL=postgresql://course:course@host.docker.internal:55432/knowledge`, because the environment wins over `.env`).
- **Redis (Class 4 on):** `REDIS_PORT=6380 make redis-up` (or `REDIS_PORT=6380 docker compose up -d redis`), then set `FIELDASSIST_REDIS_URL=redis://localhost:6380/0` in `.env` (inside the Dev Container: `export FIELDASSIST_REDIS_URL=redis://host.docker.internal:6380/0`).

**Make a moved port stick.** A port in front of one command (`PG_PORT=55432 make db-up`) is forgotten by the next `make db-up`. To keep it, put the line in `start/.env` (`.env.example` has them, commented out):

```bash
PG_PORT=55432          # make db-up
REDIS_PORT=6380        # make redis-up (Class 4 on)
ACL_PORT=8081          # make acl-up
```

The Makefile reads **only** these three lines from `.env`, never the rest of the file (so a `FIELDASSIST_LLM_PROVIDER=gemini` there can't slip into your test runs). Set the matching `FIELDASSIST_..._URL` too, as above. Each class's `start/` folder has its own `.env`, so copy the lines when you move to the next class.

**Changed `.env` or an exported variable?** Stop `make run` (Ctrl+C) and start it again. `fastapi dev` reloads only when a `.py` file changes, so it never sees a new URL or port by itself.

The integration tests read the same `FIELDASSIST_ACL_BASE_URL`. The setup check still looks at 8080 and 8000, so it keeps showing ✘ for a port you moved away from; that's fine.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| The Dev Container build stops with `Feature … failed to install` and `NO_PUBKEY 62D54FD4003F6525` | The base image ships an expired Yarn package source, so `apt-get update` fails | Our `.devcontainer/Dockerfile` removes that source. If you still see it, `git pull` for the latest repo, then F1 → **Dev Containers: Rebuild Container** |
| `✘ Docker daemon is not running` | Docker Desktop is closed or still starting | Start Docker Desktop, wait until it's ready, run the check again |
| `✘ Docker daemon not reachable from the Dev Container` | Docker Desktop stopped after the container was built | Start Docker Desktop, then F1 → **Dev Containers: Rebuild Container** |
| `✘ port 8000 is in use` | Another `make run` or app is running | Stop it (find it with `lsof -nP -iTCP:8000 -sTCP:LISTEN`), or use `make run PORT=8001`. See [Ports in use](#ports-in-use) |
| `✘ port 8080 is in use by something else` | Another app uses 8080 | Stop it, or move the mock: `ACL_PORT=8081 make acl-up` plus `FIELDASSIST_ACL_BASE_URL`, then restart `make run`. See [Ports in use](#ports-in-use) |
| `✘ uv sync failed` with `CERTIFICATE_VERIFY_FAILED` or `invalid peer certificate: UnknownIssuer` | TLS inspection by a company proxy | See [Corporate proxy and TLS inspection](#corporate-proxy-and-tls-inspection), step 3 |
| `uv sync` hangs or times out | The proxy isn't set, or PyPI is blocked | Set the proxy (step 1), or ask IT to allow `pypi.org` and `files.pythonhosted.org` |
| `make: command not found` | `make` isn't installed (Option B) | macOS: `xcode-select --install`. Ubuntu: `sudo apt-get install -y make`. Windows without WSL: see [No `make`?](#no-make-windows-without-wsl) |
| `uv: command not found` right after installing | The terminal hasn't picked up the new `PATH` | Open a new terminal, or run `source ~/.bashrc` |
| `ModuleNotFoundError: No module named 'fastapi'` | Packages aren't installed, or you're in the wrong folder | `cd classes/1-fastapi-pydantic/start && make setup`, then use `make …` or `uv run …` |
| `curl: (7) Failed to connect to localhost port 8080` | The mock ACL isn't running | `make acl-up`, then `curl -s localhost:8080/acl/v1/health` |
| `/health/ready` says `"acl":"fail"` | `FIELDASSIST_ACL_MODE=http`, but the mock is down or unreachable | `make acl-up`. Outside the Dev Container, use `FIELDASSIST_ACL_BASE_URL=http://localhost:8080`, then restart `make run` |
| Calls to the mock ACL time out only on the company network | Local traffic goes to the proxy | Set `NO_PROXY` as in step 2 |
| `make db-up` fails with `Bind for 0.0.0.0:5432 failed: port is already allocated` | Another Postgres uses port 5432 | Stop it, then `make db-up`. See [Class 2: the knowledge database](#class-2-the-knowledge-database) |
| `✘ Can't reach Postgres at postgresql://course:course@localhost:5432/knowledge` inside the Dev Container | `localhost` is the container, not your laptop | The Dev Container sets it for you; if `echo $FIELDASSIST_DATABASE_URL` is empty, run **Rebuild Container** |
| `make redis-up` fails with `Bind for 0.0.0.0:6379 failed: port is already allocated` | Another Redis uses port 6379 | Stop it, or `REDIS_PORT=6380 make redis-up` and set `FIELDASSIST_REDIS_URL`, then restart `make run`. See [Class 4: Redis](#class-4-redis-the-answer-cache) |
| `X-Cache: bypass` on every request; `/health/ready` says `"cache":"fail: Redis 7.2.5 lacks vector search, use make redis-up"` | That Redis is older than 8 (no Query Engine), often a Homebrew one | `brew services stop redis`, then `make redis-up`; or ours on another port (`REDIS_PORT=6380`, see [Ports in use](#ports-in-use)) |
| `✘ Redis at localhost:6379 is Redis 7.2.5, but the cache needs Redis 8 (vector search)` from `check-setup.sh 4` | An older Redis answers where the app will look | `brew services stop redis`; or put `REDIS_PORT=6380` and `FIELDASSIST_REDIS_URL=redis://localhost:6380/0` in `start/.env`, then `make redis-up` |
| `✘ REDIS_PORT=6380 starts our Redis there, but FIELDASSIST_REDIS_URL uses port 6379` | You moved the port but not the URL | Set `FIELDASSIST_REDIS_URL` to the same port (in `start/.env`; in the Dev Container `export` it), then restart `make run` |
| VS Code shows import errors in red, but `make check` works | VS Code picked the wrong Python | F1 → **Python: Select Interpreter** → `classes/1-fastapi-pydantic/start/.venv/bin/python` |

Still stuck? Send the trainer the full output of `bash scripts/check-setup.sh` and the command that failed.
