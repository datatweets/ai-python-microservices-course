# Setup: Windows and Mac

> **At a glance**
> - **Time:** about 45 minutes, most of it downloads. Do it once, before Day 1, at home or in the office.
> - **You finish with:** the course open in VS Code's **Dev Container**, `bash scripts/check-setup.sh` showing only ✔ lines, four green smoke tests, and Claude Code answering in tutor mode.
> - **Stuck?** Note the step and the exact message, and send them to the trainer *before* class day. [If something goes wrong](#if-something-goes-wrong) has the common fixes.
> - **To print:** [SETUP.pdf](SETUP.pdf).

You'll work in a **Dev Container**: VS Code opens the course inside a small Linux container that already has Python 3.12, `uv`, `make`, the Docker CLI and the right extensions, Claude Code included. Everyone gets the same setup, on Windows and Mac alike, so a lab that works on the trainer's screen works on yours. Nothing is installed on your laptop except Docker and VS Code.

Pick your system: [Windows](#windows) or [Mac](#mac). Then everyone does [the common steps](#common-steps-windows-and-mac).

## What you need

| | |
| --- | --- |
| Memory | 16 GB recommended, 8 GB minimum (give Docker at least 6 GB) |
| Free disk | about 30 GB (container images, packages, data) |
| Admin rights | only to install the software below; not during class |
| Accounts | a GitHub account is **not** needed, and no API key. For Claude Code: the account your company gives you |

Your company may require a licensed Docker Desktop, or a different container engine such as Rancher Desktop (set to **dockerd (moby)**). Use what your IT team provides: everything below works the same.

---

## Windows

You'll use **WSL 2**: a real Linux (Ubuntu) inside Windows. The course files live in Ubuntu, and VS Code and Docker Desktop work with them from Windows.

### W1. Turn on WSL 2 and install Ubuntu

Open **PowerShell as administrator** (Start → type *PowerShell* → *Run as administrator*):

```powershell
wsl --install
```

Restart when it asks. After the restart, Ubuntu opens and asks for a user name and password: pick any (this is your Linux user, not your Windows login). Check it in PowerShell:

```powershell
wsl -l -v
```

You should see `Ubuntu` with `VERSION 2`.

### W2. Install Docker Desktop

1. Install Docker Desktop for Windows (or your company's container engine).
2. In Docker Desktop, open **Settings**:
   - **General:** *Use the WSL 2 based engine* is on.
   - **Resources → WSL integration:** turn on **Ubuntu**.
3. Click **Apply & restart**, and wait until Docker Desktop says it's running.

### W3. Install VS Code and two extensions

Install VS Code for Windows. Then install two extensions (Extensions view, `Ctrl+Shift+X`):

- **WSL** (`ms-vscode-remote.remote-wsl`)
- **Dev Containers** (`ms-vscode-remote.remote-containers`)

### W4. Get the course, inside Ubuntu

Open **Ubuntu** from the Start menu (not PowerShell) and run:

```bash
mkdir -p ~/courses && cd ~/courses
git clone https://github.com/datatweets/ai-python-microservices-course.git
cd ai-python-microservices-course
code .
```

`code .` opens VS Code connected to Ubuntu. The first time, it installs a small server in Ubuntu: wait for it. The bottom-left corner says **WSL: Ubuntu**.

> **Why inside Ubuntu, not in `C:\`?** Files in Ubuntu's own folders are much faster for Docker than files on `C:`, and they keep Linux line endings, which the course's scripts need. If your trainer gave you a ZIP instead, unzip it into `~/courses` in Ubuntu: in File Explorer, Ubuntu's files are under **Linux → Ubuntu → home → *your user***.

Now go to [the common steps](#common-steps-windows-and-mac).

---

## Mac

Apple silicon (M1 and later) and Intel Macs both work.

### M1. Install the command-line tools

Open **Terminal** and run:

```bash
xcode-select --install
```

Click **Install** in the window that opens. This gives you `git`. If it says the tools are already installed, that's fine.

### M2. Install Docker Desktop

1. Install Docker Desktop for Mac, the version for your chip (or your company's container engine).
2. Open **Settings → Resources** and give it at least **6 GB** of memory.
3. Click **Apply & restart**, and wait until Docker Desktop says it's running.

### M3. Install VS Code and one extension

Install VS Code for Mac and move it to **Applications**. Then:

- Install the **Dev Containers** extension (`ms-vscode-remote.remote-containers`) from the Extensions view (`Cmd+Shift+X`).
- Press `Cmd+Shift+P` and run **Shell Command: Install 'code' command in PATH**, so `code .` works in Terminal.

### M4. Get the course

In Terminal:

```bash
mkdir -p ~/courses && cd ~/courses
git clone https://github.com/datatweets/ai-python-microservices-course.git
cd ai-python-microservices-course
code .
```

If your trainer gave you a ZIP instead, unzip it into `~/courses` and open that folder in VS Code.

Now go to the common steps below.

---

## Common steps (Windows and Mac)

### C1. Open the course in the Dev Container

1. Docker Desktop is running.
2. In VS Code, a message offers **Reopen in Container**: click it. (No message? Press `F1` and run **Dev Containers: Reopen in Container**.)
3. Wait for the first build: about 5–10 minutes. Click **show log** to watch it. It builds a small image, installs `uv`, and installs every day's packages. It ends with:

   ```text
   Done. Next: bash scripts/check-setup.sh
   ```

The bottom-left corner now says **Dev Container: AI-Enabled Python Microservices**. Every terminal you open in VS Code (**Terminal → New Terminal**) now runs inside the container. That's where you type every course command.

### C2. Run the setup check

In the VS Code terminal, at the repo root:

```bash
bash scripts/check-setup.sh
```

Every line should start with ✔, and the last line says:

```text
All good. You're ready for Day 1.
```

A ✘ line prints a `fix:` line under it. Do that, then run the check again. The script changes nothing except installing that day's packages (`uv sync --locked`).

### C3. Your first green check

```bash
cd classes/1-fastapi-pydantic/start
uv run pytest tests/test_smoke.py
```

```text
4 passed
```

Then start the API:

```bash
make run
```

Open <http://localhost:8000/docs> in your normal browser. You see the API's page, **Swagger UI**. Press `Ctrl+C` in the terminal to stop the API.

### C4. Claude Code, your tutor

Claude Code comes with the Dev Container: its extension is already installed inside it.

1. Open it: press `F1` and type **Claude Code**, or click its icon in VS Code.
2. Sign in when it asks, with the account your company gives you. Sign in **inside the Dev Container window**.
3. Test tutor mode. Ask:

   > I'm on Step 1.0.3 in the Day 1 workbook. Give me one hint.

   It should give you a hint, not the finished code. The course's `CLAUDE.md` file asks it to work that way. [Using Claude Code in class](reference/claude-code-in-class.md) shows good ways to ask.

No account yet, or your company hasn't approved it? Carry on: every step in the workbooks has written hints and checks.

### C5. Save time on class day (optional)

These images are needed from Day 2 on. Pull them now, at home, on a fast network:

```bash
docker pull pgvector/pgvector:pg17
docker pull redis:8.2
docker pull testcontainers/ryuk:0.8.1
docker pull python:3.12-slim
```

You're ready. Before Day 1, also do the [pre-work](prework/README.md).

---

## Each morning

1. Start Docker Desktop and open the course in VS Code (it reopens in the container).
2. Get that day's files: in the VS Code terminal, at the repo root, run `git pull`.
3. Check what that day needs, with its number:

   ```bash
   bash scripts/check-setup.sh 2      # before Day 2; use 3, 4 or 5 for the later days
   ```

4. Open that day's `WORKBOOK.md` and start at the top. In that day's `start/` folder:

| Day | Start what it needs | Good to know |
| --- | --- | --- |
| 1 · FastAPI | `make run`, open <http://localhost:8000/docs> | No Docker services. The C# ACL is a built-in fake |
| 2 · Vector search | `make db-up` | Postgres + pgvector, reached by name (`pgvector`). You build the index yourself in Lab 2.3. No paid calls |
| 3 · LangChain RAG | `make db-up`, `make index` | Model answers are recorded. No API key |
| 4 · Photos, voice, cache | `make db-up`, `make index`, `make redis-up` | Redis 8, reached by name (`redis`) |
| 5 · Testing | nothing: the tests start their own containers | Docker must be running all day |

Each `start/` folder already holds the earlier days' finished code, so you begin every day level with everyone. At the end of the day: `make db-down` and `make redis-down`.

---

## How it fits together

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
- **One port is forwarded:** 8000, for `make run`. Two `make run` at once? Start the second with `make run PORT=8001`; VS Code forwards that one too (see its **Ports** tab).
- **The tests start their own throwaway databases** with Testcontainers, on random free ports, and remove them afterwards. The Dev Container sets `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal`, the container's name for your laptop's Docker.
- **Changed `.env` or an exported variable?** Stop `make run` (Ctrl+C) and start it again. `fastapi dev` reloads only when a `.py` file changes.

## Optional: the mock C# ACL

The **mock ACL** is a small ASP.NET Core app that plays the company's C# work-order system. **The labs don't need it:** our API uses a built-in fake of it. The trainer runs the real mock on the projector. To run it yourself, in a class's `start/` folder:

```bash
make acl-up       # build and start it, and wait until it answers at mock-acl:8080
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

Retrieval uses the shipped embeddings. From Day 3, `recorded` replays shipped model responses and reports when it falls back to a fake. `fake` generates deterministic responses for tests. `gemini` makes live calls and needs the course key. The labs use local data and need no key; the "Try it live" steps at the end of Days 3 and 4, and Day 5, use the key.

To go live:

1. Get the course key from your trainer.
2. Put it in the `.env` file of the day's `start/` folder, never in code. No `.env` yet? `cp .env.example .env` first. Then:

   ```bash
   FIELDASSIST_LLM_PROVIDER=gemini
   FIELDASSIST_GOOGLE_API_KEY=the-key-from-the-trainer
   ```

3. Restart the API (`make run`).

Live mode also embeds each new question live, because the shipped vectors only know the questions asked before. Each live call writes one `live-call` line to the API log with its price and the total so far. To go back, set `FIELDASSIST_LLM_PROVIDER=recorded` and restart.

> **Never commit or share the key.** `.env` is listed in `.gitignore`, so `git status` shouldn't show it. If it ever does, stop and ask the trainer. Don't paste the key into code, chat, slides or screenshots, Never paste company data into a lab: send only the course's synthetic data.

## Corporate proxy and TLS inspection

Many company networks send traffic through a **proxy**, and some open and re-sign encrypted (TLS) traffic. Both break tools in ways that look unrelated. Your IT team should give you two things: the proxy address, and the company's **root certificate** (a public file, often ending in `.crt`).

**1. Tell Docker about the proxy.** In Docker Desktop: Settings → Resources → Proxies. Install the root certificate in your laptop's certificate store, then restart Docker.

**2. Let local traffic skip the proxy.** Calls between our API and the course services must *not* go to the proxy. Add this line under `"remoteEnv"` in `.devcontainer/devcontainer.json`, then rebuild the container:

```json
"NO_PROXY": "localhost,127.0.0.1,host.docker.internal,mock-acl,pgvector,redis,fielddx-e2e-api",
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

## If something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| VS Code never offers **Reopen in Container** | The Dev Containers extension is missing | Install it, then `F1` → **Dev Containers: Reopen in Container** |
| `✘ this terminal is not in the Dev Container` | The terminal runs on your laptop | `F1` → **Dev Containers: Reopen in Container**, then use the terminal VS Code opens inside it |
| `Cannot connect to the Docker daemon`, or the build stops at once | Docker Desktop isn't running | Start it, wait until it's ready, then **Dev Containers: Rebuild Container** |
| `✘ Docker daemon not reachable from the Dev Container` | Docker Desktop stopped after the container was built | Start Docker Desktop, then **Dev Containers: Rebuild Container** |
| The build stops with `Feature … failed to install` and `NO_PUBKEY 62D54FD4003F6525` | The base image ships an expired package source | Our `.devcontainer/Dockerfile` removes it: `git pull`, then **Dev Containers: Rebuild Container** |
| Windows: `docker: command not found` in Ubuntu | WSL integration is off | Docker Desktop → **Settings → Resources → WSL integration** → turn on Ubuntu |
| Windows: the build is very slow | The course is on `C:` | Clone it again inside Ubuntu (step W4) |
| `$'\r': command not found` or `bad interpreter` | Windows line endings got into the files | Clone again inside Ubuntu (step W4); don't copy the folder from `C:` |
| `✘ port 8000 is in use in the Dev Container` | Another `make run` is running | Stop it (Ctrl+C in its terminal), or use `make run PORT=8001` and open <http://localhost:8001/docs> |
| `✘ Can't reach the knowledge database. Start it with make db-up.`, or a 503 that says `Could not connect to the knowledge database at postgresql://course:***@pgvector:5432/knowledge` | Postgres isn't started | `make db-up` |
| `/health/ready` says `"cache":"fail: Redis not reachable ..."` | Redis isn't started | `make redis-up`. The cache comes back within 15 seconds |
| `/health/ready` says `"acl":"fail"` | `FIELDASSIST_ACL_MODE=http`, but the mock is down | `make acl-up`, then restart `make run` |
| `echo $FIELDASSIST_DATABASE_URL` prints nothing | The container was built before this setup | **Dev Containers: Rebuild Container** |
| `CERTIFICATE_VERIFY_FAILED` or `invalid peer certificate: UnknownIssuer` | TLS inspection by a company proxy | [Corporate proxy and TLS inspection](#corporate-proxy-and-tls-inspection), step 3 |
| `uv sync` or downloads hang | The proxy isn't set, or PyPI is blocked | Set the proxy (step 1), or ask IT to allow `pypi.org` and `files.pythonhosted.org` |
| Calls to the services time out only on the company network | Local traffic goes to the proxy | Set `NO_PROXY` (step 2) |
| VS Code shows import errors in red, but `make check` works | VS Code picked the wrong Python | `F1` → **Python: Select Interpreter** → the day's `start/.venv/bin/python` |
| Claude Code asks you to sign in again | You signed in outside the container | Sign in again inside the Dev Container window |

Still stuck? Send the trainer the full output of `bash scripts/check-setup.sh` and the step you were on, before class day.
