# Lab setup: Windows and Mac

> **At a glance**
> - **Time:** about 45 minutes, most of it downloads. Do it before Day 1, at home or in the office.
> - **You finish with:** the course open in VS Code, `bash scripts/check-setup.sh` showing only ✔ lines, four green smoke tests, and Claude Code answering in tutor mode.
> - **Stuck?** Note the step and the exact message, and send them to the trainer *before* class day. [SETUP.md](SETUP.md) has the details: proxies, ports and a troubleshooting table.
> - **Short version:** this page and every day's start commands [on one page](SETUP-ONE-PAGE.md) ([PDF](SETUP-ONE-PAGE.pdf)), handy to print.

You'll work in a **Dev Container**: VS Code opens the course inside a small Linux container that already has Python 3.12, `uv`, `make` and the right extensions, Claude Code included. Everyone gets the same setup, so a lab that works on the trainer's screen works on yours.

Pick your system: [Windows](#windows) or [Mac](#mac). Then everyone does [the common steps](#common-steps-windows-and-mac).

## What you need

| | |
| --- | --- |
| Memory | 16 GB recommended, 8 GB minimum |
| Free disk | about 30 GB (container images, packages, data) |
| Admin rights | only to install the software below; not during class |
| Accounts | a GitHub account is **not** needed. For Claude Code: the account your company gives you |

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

Click **Install** in the window that opens. This gives you `git` and `make`. If it says they're already installed, that's fine.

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
3. Wait for the first build: about 5–10 minutes. Click **show log** to watch it. It ends with:

   ```text
   Done. Next: bash scripts/check-setup.sh
   ```

The bottom-left corner now says **Dev Container: AI-Enabled Python Microservices**. Every terminal you open in VS Code (**Terminal → New Terminal**) now runs inside the container. That's where you type every course command.

### C2. Run the setup check

In the VS Code terminal:

```bash
bash scripts/check-setup.sh
```

Every line should start with ✔, and the last line says:

```text
All good. You're ready for Day 1.
```

A ✘ line prints a `fix:` line under it. Do that, then run the check again.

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

4. Open that day's `BUILD-PATH.md` and start at the top.

---

## If something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| VS Code never offers **Reopen in Container** | The Dev Containers extension is missing | Install it, then `F1` → **Dev Containers: Reopen in Container** |
| `Cannot connect to the Docker daemon` or the build stops at once | Docker Desktop isn't running | Start it, wait until it's ready, then **Dev Containers: Rebuild Container** |
| Windows: `docker: command not found` in Ubuntu | WSL integration is off | Docker Desktop → **Settings → Resources → WSL integration** → turn on Ubuntu |
| Windows: the build is very slow | The course is on `C:` | Clone it again inside Ubuntu (step W4) |
| `$'\r': command not found` or `bad interpreter` | Windows line endings got into the files | Clone again inside Ubuntu (step W4); don't copy the folder from `C:` |
| `✘ port 8000 is in use` | Another program has port 8000 | Stop it, or use `make run PORT=8001` and open <http://localhost:8001/docs> |
| `CERTIFICATE_VERIFY_FAILED` or downloads hang | A company proxy | [SETUP.md: corporate proxy](SETUP.md#corporate-proxy-and-tls-inspection) |
| Claude Code asks you to sign in again | You signed in outside the container | Sign in again inside the Dev Container window |

**Can't use the Dev Container at all?** Day 1 also runs with Python and `uv` installed directly (on Windows: inside Ubuntu). See [SETUP.md, Option B](SETUP.md#option-b-local-python-with-uv), and tell the trainer before class: from Day 2 on you still need Docker.
