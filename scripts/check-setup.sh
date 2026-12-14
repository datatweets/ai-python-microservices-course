#!/usr/bin/env bash
# Checks that your Dev Container is ready for one day of the course.
# Usage, from the repo root, in the Dev Container's terminal:
#   bash scripts/check-setup.sh      (Day 1)
#   bash scripts/check-setup.sh 4    (Day 4)
# Changes nothing except `uv sync --locked` in that day's start/ folder.

set -u
cd "$(dirname "$0")/.." || exit 1

CLASS="${1:-1}"
case "$CLASS" in
  1|2|3|4|5) ;;
  *) echo "Usage: bash scripts/check-setup.sh [1-5]   (the day number; default 1)"; exit 2 ;;
esac
START=""
for dir in classes/"$CLASS"-*/start; do
  [ -d "$dir" ] && START="$dir"
done
[ -n "$START" ] || START="classes/$CLASS-*/start"
failures=0

ok()   { printf '  \342\234\224 %s\n' "$1"; }                       # ✔
fail() { printf '  \342\234\230 %s\n      fix: %s\n' "$1" "$2"; failures=$((failures + 1)); }  # ✘
warn() { printf '  ! %s\n' "$1"; }                                     # not a failure

in_container() { [ -f /.dockerenv ] || [ -n "${REMOTE_CONTAINERS:-}" ] || [ -n "${CODESPACES:-}" ]; }

# Returns 0 if nothing is listening on this TCP port inside the container.
port_is_free() {
  python3 - "$1" <<'PY' 2>/dev/null
import socket, sys
s = socket.socket()
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
PY
}

# Prints what answers at host:port on the course network: "postgres", "redis <version>" or nothing.
probe() {
  python3 - "$1" "$2" <<'PY' 2>/dev/null
import socket, sys
host, port = sys.argv[1], int(sys.argv[2])
try:
    with socket.create_connection((host, port), timeout=1) as s:
        if port == 6379:
            s.sendall(b"INFO server\r\n")
            data = s.recv(4096).decode(errors="replace")
            version = [l.split(":", 1)[1].strip() for l in data.splitlines() if l.startswith("redis_version:")]
            print("redis", version[0] if version else "")
        else:
            print("up")
except OSError:
    pass
PY
}

echo "Checking your setup for AI-Enabled Python Microservices, Day $CLASS ..."
echo

# 0. The course runs in the Dev Container, on macOS and Windows alike.
if in_container; then
  ok "running in the Dev Container"
else
  fail "this terminal is not in the Dev Container" "in VS Code: F1, then Dev Containers: Reopen in Container. Run this script in its terminal"
fi

# 1. uv (installs Python packages and Python itself)
if command -v uv >/dev/null 2>&1; then
  ok "uv $(uv --version 2>/dev/null | awk '{print $2}')"
else
  fail "uv is not installed" "curl -LsSf https://astral.sh/uv/0.13.10/install.sh | sh  (then open a new terminal)"
fi

# 2. Python 3.12 (on PATH, or one that uv manages)
if command -v python3.12 >/dev/null 2>&1; then
  ok "Python $(python3.12 -c 'import platform; print(platform.python_version())')"
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' 2>/dev/null; then
  ok "Python $(python3 -c 'import platform; print(platform.python_version())')"
elif command -v uv >/dev/null 2>&1 && uv python find 3.12 >/dev/null 2>&1; then
  ok "Python 3.12 (managed by uv: $(uv python find 3.12))"
else
  fail "Python 3.12 not found" "uv python install 3.12"
fi

# 3. make
if command -v make >/dev/null 2>&1; then
  ok "make"
else
  case "$(uname -s)" in
    Darwin) fail "make is not installed" "xcode-select --install" ;;
    *)      fail "make is not installed" "sudo apt-get install -y make  (or your distro's package manager)" ;;
  esac
fi

# 4. Docker CLI and 5. Docker daemon
docker_problem() {
  if [ "$CLASS" -eq 1 ]; then
    warn "$1. Day 1's labs run without Docker; from Day 2 on you need it."
  else
    fail "$1" "$2"
  fi
}

if command -v docker >/dev/null 2>&1; then
  ok "Docker CLI $(docker --version 2>/dev/null | awk '{print $3}' | tr -d ',')"
  if docker info >/dev/null 2>&1; then
    ok "Docker daemon is running"
  elif in_container; then
    docker_problem "Docker daemon not reachable from the Dev Container" "start Docker Desktop on your laptop, then rebuild the container"
  else
    docker_problem "Docker daemon is not running" "start Docker Desktop (macOS/Windows) or: sudo systemctl start docker (Linux)"
  fi
else
  docker_problem "Docker CLI is not installed" "install Docker Desktop: https://docs.docker.com/get-docker/"
fi

# 6. Port 8000 in the container, for `make run` (VS Code forwards it to your browser)
if port_is_free 8000; then
  ok "port 8000 is free (make run)"
else
  fail "port 8000 is in use in the Dev Container" "stop the other make run (Ctrl+C in its terminal)"
fi

# 7. Day 2 on: Postgres, by name on the course network
if [ "$CLASS" -ge 2 ]; then
  if [ -n "$(probe pgvector 5432)" ]; then
    ok "Postgres + pgvector is up (pgvector:5432)"
  else
    ok "Postgres + pgvector: not started yet (make db-up starts it)"
  fi
fi

# 8. Day 4 on: Redis 8, by name on the course network (the cache needs its vector search)
if [ "$CLASS" -ge 4 ]; then
  set -- $(probe redis 6379)
  case "${2:-}" in
    "") ok "Redis: not started yet (make redis-up starts Redis 8)" ;;
    [89].*|[1-9][0-9].*) ok "Redis $2 is up (redis:6379)" ;;
    *) fail "redis:6379 is Redis $2, but the cache needs Redis 8" "make redis-down && make redis-up" ;;
  esac
fi

# 9. This day's starter project installs
if [ ! -f "$START/pyproject.toml" ]; then
  fail "$START is missing" "git pull  (the trainer publishes it before class)"
elif ! command -v uv >/dev/null 2>&1; then
  fail "can't install $START without uv" "install uv first (see above)"
elif (cd "$START" && uv sync --locked --quiet) >/dev/null 2>&1; then
  ok "$START installs (uv sync --locked)"
else
  fail "uv sync --locked failed in $START" "cd $START && uv sync --locked   (read the error)"
fi

echo
if [ "$failures" -eq 0 ]; then
  echo "All good. You're ready for Day $CLASS."
  exit 0
fi
echo "$failures check(s) need attention. Fix them, then run this script again."
exit 1
