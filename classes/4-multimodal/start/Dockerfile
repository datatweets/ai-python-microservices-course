# Field Diagnosis Assistant, Class 4. Build: make docker-build   Run: make docker-run
FROM python:3.12-slim

# uv, copied from its official image (pinned). Like using a fixed SDK version in .NET.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

# Install dependencies first: this layer is cached until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev

# Then copy the code (changes often, so it comes last).
COPY app ./app
# The WebRTC demo page (optional Lab 4.4).
COPY static ./static

# Don't run as root inside the container.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
