# Setup

> **At a glance:** one setup for everyone, on macOS and Windows: the course's **Dev Container**. Plan 20–30 minutes, once, before your first class.
> **Finish with:** `bash scripts/check-setup.sh` in the Dev Container's terminal, showing only ✔ lines.
> **First time?** Follow the step-by-step [lab setup guide for Windows and Mac](LAB-SETUP.md). This page has the details behind it.

## Why this matters

Each day is packed. A broken install costs you the morning. The setup check finds most problems in seconds, so run it at home and contact the trainer early if something stays red.

## The Dev Container

A **Dev Container** is a Docker container that VS Code opens your folder inside. It comes with Python 3.12, `uv`, `make`, the Docker CLI and the right VS Code extensions. Everyone gets the same setup, whatever their laptop runs, and nothing is installed on the laptop itself except Docker and VS Code.

**You need:**

- Docker Desktop. On Windows, enable WSL 2 first (`wsl --install`) and use Docker Desktop's WSL 2 engine.
- VS Code with the **Dev Containers** extension (`ms-vscode-remote.remote-containers`).
- At least 6 GB of memory for Docker, and about 30 GB of free disk for all five days.

**Steps:**

1. Start Docker Desktop and wait until it says it's running.
2. Clone the repo and open it in VS Code. **On Windows,** do this in an Ubuntu (WSL) terminal, so the repo lives inside WSL: it's faster, and Docker sees the same paths as the container.

   ```bash
   git clone <course-repo-url> ai-python-microservices-course
   code ai-python-microservices-course
   ```

3. When VS Code asks, choose **Reopen in Container**. (Or press F1 and run **Dev Containers: Reopen in Container**.)
4. Wait for the first build. It builds a small image from `.devcontainer/Dockerfile`, installs `uv`, and runs `uv sync --locked` in every day's `start/` folder. The last line in the log is `Done. Next: bash scripts/check-setup.sh`.
5. Open a terminal in VS Code (Terminal → New Terminal). It runs inside the container. Run the check below. Every command in the course runs in this terminal.

### How it fits together

```text
your laptop's Docker
└── one private network (fielddx-course)
    ├── workspace   the Dev Container: your terminal, make run, the tests
    ├── pgvector    Postgres + pgvector        (Day 2 on: make db-up)
    ├── redis       Redis 8, the answer cache  (Day 4 on: make redis-up)
    └── mock-acl    the mock C# work-order system (optional: make acl-up)
```

- **Services are reached by name:** `pgvector:5432`, `redis:6379`, `mock-acl:8080`. The Dev Container sets `FIELDASSIST_DATABASE_URL`, `FIELDASSIST_REDIS_URL` and `FIELDASSIST_ACL_BASE_URL` to those names for you.
- **Nothing is published on your laptop.** Another Postgres or Redis installed there, or another project's containers, can't get in the way.
- **One port is forwarded:** 8000, for `make run`. Open <http://localhost:8000/docs> in your normal browser.
- **The tests start their own throwaway databases** with Testcontainers, on random free ports, and remove them afterwards. The Dev Container sets `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal`, the container's name for your laptop's Docker.

## Check your setup

From the repo root, in the Dev Container's terminal:

```bash
bash scripts/check-setup.sh        # Day 1 (the default)
bash scripts/check-setup.sh 4      # before Day 4: any day number, 1 to 5
```

With a day number, the script checks what that day needs and installs its `start/` folder. From Day 2 on it also says whether Postgres is up, and from Day 4 on whether Redis 8 is. On a ready Dev Container you'll see this for Day 4:

```text
Checking your setup for AI-Enabled Python Microservices, Day 4 ...

  ✔ running in the Dev Container
  ✔ uv 0.13.10
  ✔ Python 3.12.11
  ✔ make
  ✔ Docker CLI 29.10.1-1
  ✔ Docker daemon is running
  ✔ port 8000 is free (make run)
  ✔ Postgres + pgvector: not started yet (make db-up starts it)
  ✔ Redis: not started yet (make redis-up starts Redis 8)
  ✔ classes/4-multimodal/start installs (uv sync --locked)

All good. You're ready for Day 4.
```

Each ✘ line prints a `fix:` line under it. Do that, then run the script again. The script changes nothing except running `uv sync --locked` in that day's project.

Then confirm the Day 1 project runs its smoke tests:

```bash
cd classes/1-fastapi-pydantic/start
uv run pytest tests/test_smoke.py
```

```text
tests/test_smoke.py ....                                                 [100%]

============================== 4 passed in 0.02s ===============================
```

## Optional: the mock C# ACL

The **mock ACL** is a small ASP.NET Core app that plays the company's C# work-order system. **The labs don't need it:** our API uses a built-in fake of it. The trainer runs the real mock on the projector. To run it yourself, in a class's `start/` folder:

```bash
make acl-up       # build and start it (mock-acl:8080 on the course network)
curl -s mock-acl:8080/acl/v1/health
make acl-logs     # watch its one-line request log (Ctrl+C to stop watching)
make acl-down     # stop it at the end of the day
```

The health check answers `{"status":"ok"}`. The first `make acl-up` builds the image, which can take a few minutes. After that it starts in about a second.

To make our API call the real mock instead of the built-in fake, set `FIELDASSIST_ACL_MODE=http`. The easiest way is a `.env` file in the `start/` folder:

```bash
cp .env.example .env      # then set FIELDASSIST_ACL_MODE=http in .env
```

`.env.example` explains every `FIELDASSIST_*` setting. Environment variables win over `.env`.

## Day 2: the knowledge database

From Day 2 on you need Postgres with the **pgvector** extension. Run these in a day's `start/` folder:

```bash
make db-up        # start Postgres + pgvector and wait until it's healthy
make db-psql      # a SQL prompt in the "knowledge" database (\q to leave)
make db-down      # stop it at the end of the day (the data stays in a Docker volume)
```

The user, password and database are `course` / `course` / `knowledge`. The app finds it at `postgresql://course:course@pgvector:5432/knowledge`, set for you by the Dev Container.

Day 2 makes no paid API calls by default: the Gemini vectors for the manuals and a cache of query vectors ship in `data/embeddings/`. Live embedding calls happen only with `FIELDASSIST_EMBEDDING_PROVIDER=gemini` and a key (see below).

## Day 4: Redis (the answer cache)

Day 4 adds **Redis 8**, a cache for `/diagnose` answers. Run these in the day's `start/` folder:

```bash
make redis-up     # start Redis 8 and wait until it's healthy
make redis-cli    # a Redis prompt (try: FT.INFO fielddx-cache-idx), `exit` to leave
make redis-down   # stop it (cached answers are lost: that's fine, it's only a cache)
```

Our Redis keeps nothing on disk (`docker-compose.yml` starts it with `--save "" --appendonly no`), so after `make redis-down` it starts empty. A cache needs no backup: every answer can be made again. The app finds it at `redis://redis:6379/0`.

**Redis is optional for the app.** If it's down, `/diagnose` still answers, with the header `X-Cache: bypass`. The log says `Cache off (X-Cache: bypass): Redis not reachable (ConnectionError) at redis://redis:6379/0; use make redis-up.` once, and `curl -s localhost:8000/health/ready` shows `"cache":"fail: ..."` (still 200: the cache is optional).

## Recorded, fake and live model responses

Retrieval uses the shipped embeddings. From the diagnosis day, `recorded` replays shipped model responses and reports when it falls back to a fake. `fake` generates deterministic responses for tests. `gemini` makes live calls and needs an approved account. The labs use local data and need no model key.

To try live answers, when your trainer says your company allows it:

1. Get an API key from your trainer (or from Google AI Studio, if your company approves it).
2. Put it in the `.env` file of the day's `start/` folder, never in code:

   ```bash
   FIELDASSIST_LLM_PROVIDER=gemini
   FIELDASSIST_GOOGLE_API_KEY=your-key-here
   ```

3. Restart the API (`make run`).

> **Never commit your key.** `.env` is listed in `.gitignore`, so `git status` shouldn't show it. If it ever does, stop and ask the trainer. Never paste company data into a lab: send only the course's synthetic data.

## Corporate proxy and TLS inspection

Many company networks send traffic through a **proxy**, and some open and re-sign encrypted (TLS) traffic. Both break tools in ways that look unrelated. Your IT team should give you two things: the proxy address, and the company's **root certificate** (a public file, often ending in `.crt`).

**1. Tell Docker about the proxy.** In Docker Desktop: Settings → Resources → Proxies. Install the root certificate in your laptop's certificate store, then restart Docker.

**2. Let local traffic skip the proxy.** Calls between our API and the course services must *not* go to the proxy. Add this under `"remoteEnv"` in `.devcontainer/devcontainer.json`, then rebuild the container:

```bash
NO_PROXY=localhost,127.0.0.1,host.docker.internal,mock-acl,pgvector,redis
```

Also add the same list as `noProxy` in `~/.docker/config.json` if IT set a proxy there.

**3. Trust the root certificate inside the Dev Container.** Save the file in the repo, for example as `.devcontainer/certs/company-root-ca.crt`. Then, in the container terminal:

```bash
sudo cp .devcontainer/certs/company-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
export UV_NATIVE_TLS=true
```

`SSL_CERT_FILE` points Python and `uv` at the system's certificate list. `UV_NATIVE_TLS` tells `uv` to use it when downloading packages. Put the two `export` lines in `~/.bashrc` (or in `"remoteEnv"`) so they survive a restart.

**4. From Day 2 on,** the app loads the operating system's certificate store when it starts, so the Gemini and Pinecone libraries trust your company certificate too. If a live Gemini call still fails with a certificate error, tell the trainer. Fake mode always works.

## Port 8000

`make run` serves on port 8000 inside the container, and VS Code forwards it to <http://localhost:8000> on your laptop. Two `make run` at once? Start the second with `make run PORT=8001`; VS Code forwards that one too (see the **Ports** tab).

**Changed `.env` or an exported variable?** Stop `make run` (Ctrl+C) and start it again. `fastapi dev` reloads only when a `.py` file changes.

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `✘ this terminal is not in the Dev Container` | The terminal runs on your laptop | F1 → **Dev Containers: Reopen in Container**, then use the terminal VS Code opens inside it |
| The Dev Container build stops with `Feature … failed to install` and `NO_PUBKEY 62D54FD4003F6525` | The base image ships an expired Yarn package source | Our `.devcontainer/Dockerfile` removes it. `git pull` for the latest repo, then F1 → **Dev Containers: Rebuild Container** |
| `✘ Docker daemon not reachable from the Dev Container` | Docker Desktop stopped after the container was built | Start Docker Desktop, then F1 → **Dev Containers: Rebuild Container** |
| `✘ port 8000 is in use in the Dev Container` | Another `make run` is running | Stop it (Ctrl+C in its terminal), or `make run PORT=8001` |
| `✘ uv sync failed` with `CERTIFICATE_VERIFY_FAILED` or `invalid peer certificate: UnknownIssuer` | TLS inspection by a company proxy | See [Corporate proxy and TLS inspection](#corporate-proxy-and-tls-inspection), step 3 |
| `uv sync` hangs or times out | The proxy isn't set, or PyPI is blocked | Set the proxy (step 1), or ask IT to allow `pypi.org` and `files.pythonhosted.org` |
| `✘ Can't reach the knowledge database. Start it with make db-up.`, or a 503 that says `Could not connect to the knowledge database at postgresql://course:***@pgvector:5432/knowledge` | Postgres isn't started | `make db-up` |
| `/health/ready` says `"cache":"fail: Redis not reachable ..."` | Redis isn't started | `make redis-up`. The cache comes back within 15 seconds |
| `/health/ready` says `"acl":"fail"` | `FIELDASSIST_ACL_MODE=http`, but the mock is down | `make acl-up`, then restart `make run` |
| Calls to the services time out only on the company network | Local traffic goes to the proxy | Set `NO_PROXY` as in step 2 |
| `echo $FIELDASSIST_DATABASE_URL` prints nothing | The container was built before this setup | F1 → **Dev Containers: Rebuild Container** |
| VS Code shows import errors in red, but `make check` works | VS Code picked the wrong Python | F1 → **Python: Select Interpreter** → the day's `start/.venv/bin/python` |

Still stuck? Send the trainer the full output of `bash scripts/check-setup.sh` and the command that failed.
