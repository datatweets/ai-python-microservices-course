#!/usr/bin/env bash
# Checks that your machine (or Dev Container) is ready for one class of the course.
# Usage, from the repo root:  bash scripts/check-setup.sh      (Class 1)
#                             bash scripts/check-setup.sh 4    (Class 4)
# Works on macOS (bash 3.2), Linux and inside the Dev Container.
# Changes nothing except `uv sync` in that class's start/ folder.

set -u
cd "$(dirname "$0")/.." || exit 1

CLASS="${1:-1}"
case "$CLASS" in
  1|2|3|4|5) ;;
  *) echo "Usage: bash scripts/check-setup.sh [1-5]   (the class number; default 1)"; exit 2 ;;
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

# Returns 0 if nothing is listening on the TCP port (on this machine or container).
port_is_free() {
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$1" <<'PY' 2>/dev/null
import socket, sys
s = socket.socket()
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
PY
  elif command -v lsof >/dev/null 2>&1; then
    ! lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
  else
    return 0  # can't check; assume free
  fi
}

# Prints the last NAME=value line of $START/.env (quotes and a trailing # comment removed).
env_file_value() {
  [ -f "$START/.env" ] || return 0
  sed -n "s/^$1=//p" "$START/.env" | tail -n 1 | sed -e 's/[[:space:]]#.*$//' -e 's/^[[:space:]]*//' \
    -e 's/[[:space:]]*$//' -e 's/^"\(.*\)"$/\1/' -e "s/^'\\(.*\\)'$/\\1/"
}

# The value the app (or the Makefile) sees: the environment wins over $START/.env.
setting() {
  eval "value=\${$1:-}"
  [ -n "$value" ] || value="$(env_file_value "$1")"
  printf '%s' "$value"
}

# Prints "host port version" for the Redis at a redis:// URL (version empty if none answers).
redis_probe() {
  command -v python3 >/dev/null 2>&1 || return 0
  python3 - "$1" <<'PY' 2>/dev/null
import socket, sys
from urllib.parse import urlsplit
url = urlsplit(sys.argv[1])
host, port, version = url.hostname or "localhost", url.port or 6379, ""
try:
    with socket.create_connection((host, port), timeout=1) as s:
        s.sendall(b"INFO server\r\n")
        data = s.recv(4096).decode(errors="replace")
    for line in data.splitlines():
        if line.startswith("redis_version:"):
            version = line.split(":", 1)[1].strip()
except OSError:
    pass
print(host, port, version)
PY
}

echo "Checking your setup for AI-Enabled Python Microservices, Class $CLASS ..."
echo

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
if command -v docker >/dev/null 2>&1; then
  ok "Docker CLI $(docker --version 2>/dev/null | awk '{print $3}' | tr -d ',')"
  if docker info >/dev/null 2>&1; then
    ok "Docker daemon is running"
  elif in_container; then
    fail "Docker daemon not reachable from the Dev Container" "start Docker Desktop on your laptop, then rebuild the container"
  else
    fail "Docker daemon is not running" "start Docker Desktop (macOS/Windows) or: sudo systemctl start docker (Linux)"
  fi
else
  fail "Docker CLI is not installed" "install Docker Desktop: https://docs.docker.com/get-docker/"
fi

# 6. Ports: 8000 for our API, 8080 for the mock C# ACL
if port_is_free 8000; then
  ok "port 8000 is free (our Python API)"
else
  fail "port 8000 is in use" "stop the other program (find it with: lsof -nP -iTCP:8000 -sTCP:LISTEN)"
fi
if curl -fsS -m 2 http://localhost:8080/acl/v1/health >/dev/null 2>&1; then
  ok "port 8080 is used by the mock C# ACL (that's fine)"
elif port_is_free 8080; then
  ok "port 8080 is free (mock C# ACL)"
else
  fail "port 8080 is in use by something else" "stop it (find it with: lsof -nP -iTCP:8080 -sTCP:LISTEN)"
fi

# 7. Class 2 on: Postgres on 5432 (ours, or free)
if [ "$CLASS" -ge 2 ]; then
  if port_is_free 5432 && ! docker ps --filter publish=5432 --format '{{.Names}}' 2>/dev/null | grep -q .; then
    ok "port 5432 is free (Postgres + pgvector: make db-up)"
  elif docker ps --filter publish=5432 --format '{{.Image}}' 2>/dev/null | grep -q pgvector; then
    ok "port 5432 is used by the course pgvector (that's fine)"
  elif in_container; then
    ok "port 5432: can't tell from inside the container (make db-up will say if it's busy)"
  else
    fail "port 5432 is in use by another Postgres" "stop it, or put PG_PORT=55432 in $START/.env (see SETUP.md, Ports in use)"
  fi
fi

# 8. Class 4 on: the Redis the app will use (FIELDASSIST_REDIS_URL) must be Redis 8, because
#    the cache needs its vector search. Class 5 doesn't need it: its tests start their own Redis.
if [ "$CLASS" -ge 4 ]; then
  redis_url="$(setting FIELDASSIST_REDIS_URL)"
  if [ -z "$redis_url" ]; then
    redis_url=redis://localhost:6379/0
    in_container && redis_url=redis://host.docker.internal:6379/0
  fi
  redis_port="$(setting REDIS_PORT)"  # where `make redis-up` publishes ours (default 6379)
  set -- $(redis_probe "$redis_url")
  host="${1:-localhost}"; port="${2:-6379}"; version="${3:-}"
  new_port=6380
  [ -n "$redis_port" ] && [ "$redis_port" != 6379 ] && new_port="$redis_port"
  url_host=localhost
  in_container && url_host=host.docker.internal
  new_url="redis://$url_host:$new_port/0"
  if [ -n "${FIELDASSIST_REDIS_URL:-}" ]; then  # set in the environment: it wins over .env
    move="put REDIS_PORT=$new_port in $START/.env and export FIELDASSIST_REDIS_URL=$new_url"
    url_fix="export FIELDASSIST_REDIS_URL=$new_url  (the environment wins over .env)"
  else
    move="put REDIS_PORT=$new_port and FIELDASSIST_REDIS_URL=$new_url in $START/.env"
    url_fix="set FIELDASSIST_REDIS_URL=$new_url in $START/.env"
  fi
  if [ -n "$redis_port" ] && [ "$redis_port" != "$port" ]; then
    problem="REDIS_PORT=$redis_port starts our Redis there, but FIELDASSIST_REDIS_URL uses port $port"
    fix="$url_fix, then restart make run  (SETUP.md, Ports in use)"
  else
    problem="Redis at $host:$port is Redis $version, but the cache needs Redis 8 (vector search)"
    fix="stop it (Homebrew: brew services stop redis), or $move  (SETUP.md, Ports in use)"
    case "$version" in
      "") problem="" ; ok "Redis at $host:$port: none yet (make redis-up starts Redis 8)" ;;
      [89].*|[1-9][0-9].*) problem="" ; ok "Redis at $host:$port: Redis $version (the answer cache)" ;;
    esac
  fi
  if [ -n "$problem" ] && [ "$CLASS" -ge 5 ]; then
    warn "$problem: fine for Class 5 (its tests start their own Redis 8)"
  elif [ -n "$problem" ]; then
    fail "$problem" "$fix"
  fi
fi

# 9. This class's starter project installs
if [ ! -f "$START/pyproject.toml" ]; then
  fail "$START is missing" "git pull  (the trainer publishes it before class)"
elif ! command -v uv >/dev/null 2>&1; then
  fail "can't install $START without uv" "install uv first (see above)"
elif (cd "$START" && uv sync --quiet) >/dev/null 2>&1; then
  ok "$START installs (uv sync)"
else
  fail "uv sync failed in $START" "cd $START && uv sync   (read the error; a proxy may block PyPI)"
fi

echo
if [ "$failures" -eq 0 ]; then
  echo "All good. You're ready for Class $CLASS."
  exit 0
fi
echo "$failures check(s) need attention. Fix them, then run this script again."
exit 1
