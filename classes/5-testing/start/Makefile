# Day 5: testing, CI and the end-to-end run. Type `make help` to see every command.
CLASS := 5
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
# `make db-up / redis-up / acl-up` uses them too. Or once: make db-up PG_PORT=55432
env_port = $(shell sed -n 's/^$(1)=["]*\([0-9][0-9]*\).*/\1/p' .env 2>/dev/null | tail -n 1)
PG_PORT ?= $(call env_port,PG_PORT)
REDIS_PORT ?= $(call env_port,REDIS_PORT)
ACL_PORT ?= $(call env_port,ACL_PORT)
PORT_VARS := $(foreach v,PG_PORT REDIS_PORT ACL_PORT,$(if $($(v)),$(v)))
ifneq ($(PORT_VARS),)
export $(PORT_VARS)
endif
# Port for `make run` and `make docker-run`. Port busy? Try: make run PORT=8001
PORT ?= 8000
BIND_HOST ?= 127.0.0.1
# Voice clips for `make demo-voice` (names in data/audio, without .wav); TTS=0 for text only
CLIPS ?= q01-fan-seated q04-sensitivity
TTS ?= 1
# X-Tenant-ID for `make demo-voice`; empty = a fresh demo-<id> each run (first answer: a miss)
TENANT ?=
# Day 5: the end-to-end stack (compose.e2e.yml). Port 8000 busy? make e2e-up E2E_PORT=8001
E2E_PORT ?= 8000
E2E_PROJECT ?= fielddx-e2e
# Native runs publish on loopback. A Dev Container reaches the host's published port.
E2E_BIND_HOST ?= $(if $(wildcard /.dockerenv),0.0.0.0,127.0.0.1)
# The course repo root (it holds data/): the folder of the course compose file.
COURSE_ROOT := $(abspath $(dir $(COMPOSE_FILE)))
# The same folder as your laptop's Docker sees it (for the data/ bind mount). Inside the Dev
# Container that is another path: devcontainer.json sets LOCAL_WORKSPACE_FOLDER to it.
HOST_COURSE_ROOT ?= $(or $(LOCAL_WORKSPACE_FOLDER),$(COURSE_ROOT))
# Where `make e2e-demo` finds the API: this machine, or (from inside a container such as the
# Dev Container) your laptop. Override it: make e2e-demo SERVER=http://localhost:8001
E2E_HOST ?= $(if $(wildcard /.dockerenv),host.docker.internal,localhost)
SERVER ?= http://$(E2E_HOST):$(E2E_PORT)
# ACL=mock adds the mock C# ACL to the stack (the trainer's projector run); empty = built-in fake.
ACL ?=
# The mock ACL image `make acl-up` built: <course folder name>-mock-acl (compose's naming).
MOCK_ACL_IMAGE ?= $(shell basename "$(COURSE_ROOT)" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9_-')-mock-acl
E2E_ACL = $(if $(filter mock,$(ACL)),--profile acl,)
E2E = COURSE_ROOT="$(COURSE_ROOT)" HOST_COURSE_ROOT="$(HOST_COURSE_ROOT)" MOCK_ACL_IMAGE=$(MOCK_ACL_IMAGE) \
	E2E_ACL_MODE=$(if $(filter mock,$(ACL)),http,fake) E2E_BIND_HOST=$(E2E_BIND_HOST) \
	E2E_PORT=$(E2E_PORT) docker compose -p $(E2E_PROJECT) -f compose.e2e.yml
# Jobs for `make ci-local`, e.g. JOBS="lint unit" (empty = all four, in order)
JOBS ?=

.PHONY: help setup run check lab lint format openapi docker-build docker-run acl-up acl-down acl-logs \
	db-up db-down db-psql index eval-retrieval eval record redis-up redis-down redis-cli \
	demo-vision demo-voice demo-cache cache-invalidate webrtc-check record-multimodal \
	test-all test-unit test-integration snapshot ci-local e2e-up e2e-demo e2e-down e2e-logs

help: ## Show this list of commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-15s %s\n", $$1, $$2}'

setup: ## Install Python packages into .venv (run once)
	uv sync --locked

run: ## Start the API with auto-reload on http://localhost:8000 (docs at /docs; PORT=8001 to change)
	uv run fastapi dev app/main.py --host $(BIND_HOST) --port $(PORT)

check: ## Run every test and show lab progress (not the optional WebRTC lab: make webrtc-check)
	uv run pytest -m "not webrtc"

lab: ## Run one lab's tests, e.g. `make lab N=3`
	uv run pytest -m lab$(CLASS)_$(N)

test-all: ## EVERY test, Docker required (container tests fail instead of skipping), WebRTC too
	FIELDASSIST_REQUIRE_DOCKER=1 uv run --group webrtc pytest

test-unit: ## The CI unit job: everything that needs no Docker
	uv run pytest -m "not db and not redis and not eval"

test-integration: ## The CI integration job: the Testcontainers tests (Docker required)
	FIELDASSIST_REQUIRE_DOCKER=1 uv run pytest -m "db or redis"

snapshot: ## Rewrite contracts/openapi.snapshot.json after an API change you meant (review the diff!)
	uv run pytest tests/test_lab5_2_contracts.py --update-snapshot -q

ci-local: ## Dry-run .github/workflows/ci.yml here: each job's commands in order (JOBS="lint unit")
	uv run python -m scripts.ci_local $(JOBS)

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

index: ## Build/refresh the knowledge index (EMBEDDER=precomputed|local|gemini; ARGS=--full re-embeds all)
	uv run python -m app.ingest.build --embedder $(EMBEDDER) $(ARGS)

eval-retrieval: ## Score retrieval on the golden set (hit@5, MRR); ARGS=--no-filter for no filters
	uv run python -m app.eval.retrieval_eval $(ARGS)

eval: ## Score /diagnose on the golden set (answerable, abstention, injection, tokens, cost)
	uv run python -m app.eval.rag_eval $(ARGS)

record: ## (trainer only) Refresh data/recordings/rag with live Gemini answers (needs a key)
	@test -f app/eval/record.py || (echo "make record is for the trainer: the recordings ship with the course." && exit 1)
	uv run python -m app.eval.record

redis-up: ## Start Redis 8 on localhost:6379 and wait until it is ready (the answer cache)
	$(COMPOSE) up -d --wait redis

redis-down: ## Stop Redis (cached answers are lost: it is only a cache)
	$(COMPOSE) stop redis

redis-cli: ## Open a Redis prompt (try: FT.INFO fielddx-cache-idx, KEYS fielddx:cache:*)
	$(COMPOSE) exec redis redis-cli

demo-vision: ## Rack-check every photo in data/images and compare with labels.json (API running)
	uv run python -m scripts.demo_vision --server http://localhost:$(PORT)

demo-voice: ## Ask the voice clips CLIPS="..." over the WebSocket; TTS=0 text only, TENANT=... (API running)
	uv run python -m scripts.demo_voice $(CLIPS) --server ws://localhost:$(PORT) --tts $(TTS) $(if $(TENANT),--tenant $(TENANT))

demo-cache: ## Ask a question, then a paraphrase: miss, then hit-semantic, with timings (API running)
	uv run python -m scripts.demo_cache --server http://localhost:$(PORT)

cache-invalidate: ## Delete cached answers of older index versions (after `make index` changed rows)
	uv run python -m app.services.cache $(ARGS)

webrtc-check: ## Optional Lab 4.4: run its tests (installs the WebRTC packages on first use)
	uv run --group webrtc pytest -m webrtc

record-multimodal: ## (trainer only) Record vision, STT, RAG and TTS answers (needs a key), STEP=...
	@test -f app/eval/record_multimodal.py || (echo "make record-multimodal is for the trainer: the recordings ship with the course." && exit 1)
	uv run python -m app.eval.record_multimodal --step $(STEP) $(ARGS)

e2e-up: ## Start the whole assistant: pgvector, Redis and this API (ACL=mock adds the C# mock)
	$(E2E) build api
	$(E2E) $(E2E_ACL) up -d --wait
	@echo "✔ The assistant is up on http://localhost:$(E2E_PORT) (docs at /docs). Next: make e2e-demo"

e2e-demo: ## Run the end-to-end scenario against `make e2e-up` and print a checklist (SERVER=...)
	uv run python -m scripts.e2e_demo --server $(SERVER)

e2e-logs: ## Follow the API logs of the end-to-end stack (and the mock C# ACL's, with ACL=mock)
	$(E2E) $(E2E_ACL) logs -f api $(if $(E2E_ACL),mock-acl,)

e2e-down: ## Stop the end-to-end stack and delete its data (it is all throwaway)
	$(E2E) --profile acl down -v --remove-orphans
