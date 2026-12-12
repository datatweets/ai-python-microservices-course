# Day 3: LLM orchestration (LangChain + Gemini RAG). Type `make help` to see every command.
CLASS := 3
# The course repo's docker-compose.yml: found from classes/N/start (or solution) in the
# course repo, and from solutions/day-N in the trainer repo (the course repo is a sibling).
COMPOSE_FILE ?= $(firstword $(wildcard ../../../docker-compose.yml \
	../../../ai-python-microservices-course/docker-compose.yml) ../../../docker-compose.yml)
# Override to use another compose project, e.g. make db-up COMPOSE="docker compose -p mytest -f ..."
COMPOSE ?= docker compose -f $(COMPOSE_FILE)
# Extra options for the eval commands, e.g. make eval-retrieval ARGS=--no-filter
ARGS ?=
# Which vectors `make index` writes: precomputed (default, no API calls) | local | gemini
EMBEDDER ?= precomputed
# Host ports of the compose services. Port busy? Put e.g. PG_PORT=55432 in .env. The
# Makefile reads ONLY these port lines from .env (never the rest), so every later
# `make db-up / acl-up` uses them too. Or once: make db-up PG_PORT=55432
env_port = $(shell sed -n 's/^$(1)=["]*\([0-9][0-9]*\).*/\1/p' .env 2>/dev/null | tail -n 1)
PG_PORT ?= $(call env_port,PG_PORT)
ACL_PORT ?= $(call env_port,ACL_PORT)
PORT_VARS := $(foreach v,PG_PORT ACL_PORT,$(if $($(v)),$(v)))
ifneq ($(PORT_VARS),)
export $(PORT_VARS)
endif
# Port for `make run` and `make docker-run`. Port busy? Try: make run PORT=8001
PORT ?= 8000
BIND_HOST ?= 127.0.0.1

.PHONY: help setup run check lab lint format openapi docker-build docker-run acl-up acl-down acl-logs \
	db-up db-down db-psql index eval-retrieval eval record

help: ## Show this list of commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-15s %s\n", $$1, $$2}'

setup: ## Install Python packages into .venv (run once)
	uv sync --locked

run: ## Start the API with auto-reload on http://localhost:8000 (docs at /docs; PORT=8001 to change)
	uv run fastapi dev app/main.py --host $(BIND_HOST) --port $(PORT)

check: ## Run every test and show lab progress
	uv run pytest

lab: ## Run one lab's tests, e.g. `make lab N=3`
	uv run pytest -m lab$(CLASS)_$(N)

lint: ## Check code style with ruff
	uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix code style with ruff
	uv run ruff format . && uv run ruff check --fix .

openapi: ## Write the OpenAPI contract to openapi.json (used by the C# team)
	uv run python -m app.export_openapi openapi.json

docker-build: ## Build this service as a Docker image
	docker build -t fielddx-class$(CLASS) .

docker-run: ## Run the Docker image on port 8000 (PORT=8001 to change)
	docker run --rm -p $(BIND_HOST):$(PORT):8000 fielddx-class$(CLASS)

acl-up: ## Start the mock C# ACL on http://localhost:8080
	$(COMPOSE) up -d --build mock-acl

acl-down: ## Stop the mock C# ACL
	$(COMPOSE) stop mock-acl

acl-logs: ## Follow the mock C# ACL logs
	$(COMPOSE) logs -f mock-acl

db-up: ## Start Postgres + pgvector on localhost:5432 and wait until it is ready
	$(COMPOSE) up -d --wait pgvector

db-down: ## Stop Postgres (the data stays in the pgvector-data volume)
	$(COMPOSE) stop pgvector

db-psql: ## Open a SQL prompt in the knowledge database
	$(COMPOSE) exec pgvector psql -U course -d knowledge

index: ## Build/refresh the knowledge index (EMBEDDER=precomputed|local|gemini)
	uv run python -m app.ingest.build --embedder $(EMBEDDER)

eval-retrieval: ## Score retrieval on the golden set (hit@5, MRR); ARGS=--no-filter for no filters
	uv run python -m app.eval.retrieval_eval $(ARGS)

eval: ## Score /diagnose on the golden set (answerable, abstention, injection, tokens, cost)
	uv run python -m app.eval.rag_eval $(ARGS)

record: ## (trainer only) Refresh data/recordings/rag with live Gemini answers (needs a key)
	@test -f app/eval/record.py || (echo "make record is for the trainer: the recordings ship with the course." && exit 1)
	uv run python -m app.eval.record
