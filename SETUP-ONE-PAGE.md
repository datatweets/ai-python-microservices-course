# Lab setup on one page

> Do this once, before Day 1 (about 45 minutes, mostly downloads). You're done when `bash scripts/check-setup.sh` shows only ✔ lines. Step-by-step help: [LAB-SETUP.md](LAB-SETUP.md). Proxies, ports and fixes: [SETUP.md](SETUP.md).

**You need:** 16 GB memory (8 GB minimum), about 30 GB free disk, and admin rights to install. No GitHub account and no API key.

## 1. Install the tools (once)

| | Windows | Mac |
| --- | --- | --- |
| Linux and build tools | PowerShell as admin: `wsl --install`, restart, pick a Linux user name | Terminal: `xcode-select --install` |
| Docker Desktop | Settings: **WSL 2 engine** on, **Resources → WSL integration → Ubuntu** on | Settings → Resources: **6 GB** memory or more |
| VS Code extensions | **WSL** and **Dev Containers** | **Dev Containers**, then `Cmd+Shift+P` → **Install 'code' command in PATH** |

## 2. Get the course and open it

On Windows, type this in the **Ubuntu** app (never in `C:\`). On a Mac, use Terminal.

```bash
mkdir -p ~/courses && cd ~/courses
git clone https://github.com/datatweets/ai-python-microservices-course.git
cd ai-python-microservices-course && code .
```

With Docker Desktop running, click **Reopen in Container** in VS Code (or `F1` → **Dev Containers: Reopen in Container**). The first build takes 5–10 minutes and ends with `Done. Next: bash scripts/check-setup.sh`. From now on, type every command in a VS Code terminal (**Terminal → New Terminal**).

## 3. Check it and save time later

```bash
bash scripts/check-setup.sh                                  # ends: All good. You're ready for Day 1.
cd classes/1-fastapi-pydantic/start && uv run pytest tests/test_smoke.py   # 4 passed
docker pull pgvector/pgvector:pg17 && docker pull redis:8.2 && docker pull python:3.12-slim
```

The images are for Days 2–5. Pull them at home on a fast network. Then do the [pre-work](prework/README.md).

## Each morning

Start Docker Desktop and open the course in VS Code. At the repo root, run `git pull`, then the day's check with its number: `bash scripts/check-setup.sh 2` (2 to 5). Then, in that day's `start/` folder:

| Day | Start what it needs | Good to know |
| --- | --- | --- |
| 1 · FastAPI | `make run`, open <http://localhost:8000/docs> | No Docker services. The C# ACL is a built-in fake |
| 2 · Vector search | `make db-up`, `make index` | Postgres + pgvector, reached by name (`pgvector`). No paid calls |
| 3 · LangChain RAG | `make db-up`, `make index` | Model answers are recorded. No API key |
| 4 · Photos, voice, cache | `make db-up`, `make index`, `make redis-up` | Redis 8, reached by name (`redis`) |
| 5 · Testing | nothing: the tests start their own containers | Docker must be running all day |

Each `start/` folder already holds the earlier days' finished code, so you begin every day level with everyone. At the end of the day: `make db-down` and `make redis-down`.

## If something fails

| You see | Do this |
| --- | --- |
| A ✘ line in the check | Run the `fix:` line printed under it, then the check again |
| `Cannot connect to the Docker daemon` | Start Docker Desktop, then `F1` → **Dev Containers: Rebuild Container** |
| `✘ port 8000 is in use in the Dev Container` | Another `make run` is running: stop it, or `make run PORT=8001` |
| `CERTIFICATE_VERIFY_FAILED`, or downloads hang | Company proxy: see [SETUP.md, Corporate proxy](SETUP.md#corporate-proxy-and-tls-inspection) |
| Windows: slow build, or `$'\r': command not found` | Clone again inside Ubuntu, not on `C:` |

Still stuck? Send the trainer the full output of `bash scripts/check-setup.sh` and the step you were on, before class day.
