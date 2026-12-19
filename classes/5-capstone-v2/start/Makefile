# Day 5, ship verify-rack: one feature, built, tested, live and evaluated. Type `make help` to see every command.
CLASS := 5
# LLM=gemini makes a command use the live model (the key comes from .env). Empty = recorded.
LLM ?=
LIVE_ENV = $(if $(LLM),FIELDASSIST_LLM_PROVIDER=$(LLM),)
# The API log that `make run` writes and `make cost` reads.
LOG ?= api.log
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
# Port for `make run`. Port busy? Try: make run PORT=8001
PORT ?= 8000
BIND_HOST ?= 127.0.0.1
# The course's Docker network (project fielddx-course in docker-compose.yml). `make docker-run`
# joins it, so the Dev Container reaches the image by name.
COURSE_NETWORK ?= fielddx-course_default
# Where `make acl-up` waits for the mock C# ACL to answer.
ACL_URL ?= $(or $(FIELDASSIST_ACL_BASE_URL),http://mock-acl:8080)
# Voice clips for `make demo-voice` (names in data/audio, without .wav); TTS=0 for text only
CLIPS ?= q01-fan-seated q04-sensitivity
TTS ?= 1
# X-Tenant-ID for `make demo-voice`; empty = a fresh demo-<id> each run (first answer: a miss)
TENANT ?=
# Where `make demo-voice` saves the spoken answers, e.g. OUT=answers (open them in VS Code)
OUT ?=
# Day 5: the end-to-end stack (compose.e2e.yml). A second stack? make e2e-up E2E_PROJECT=mine
E2E_PROJECT ?= fielddx-e2e
# The course repo root (it holds data/): the folder of the course compose file.
COURSE_ROOT := $(abspath $(dir $(COMPOSE_FILE)))
# The same folder as your laptop's Docker sees it (for the data/ bind mount). Inside the Dev
# Container that is another path: devcontainer.json sets LOCAL_WORKSPACE_FOLDER to it.
HOST_COURSE_ROOT ?= $(or $(LOCAL_WORKSPACE_FOLDER),$(COURSE_ROOT))
# Where `make e2e-demo` finds the API: by name, on the course network (from the Dev Container).
SERVER ?= http://$(E2E_PROJECT)-api:8000
# ACL=mock adds the mock C# ACL to the stack (the trainer's projector run); empty = built-in fake.
ACL ?=
# The mock ACL image `make acl-up` builds (docker-compose.yml names it).
MOCK_ACL_IMAGE ?= fielddx-mock-acl
E2E_ACL = $(if $(filter mock,$(ACL)),--profile acl,)
E2E = COURSE_ROOT="$(COURSE_ROOT)" HOST_COURSE_ROOT="$(HOST_COURSE_ROOT)" MOCK_ACL_IMAGE=$(MOCK_ACL_IMAGE) \
	E2E_ACL_MODE=$(if $(filter mock,$(ACL)),http,fake) E2E_PROJECT=$(E2E_PROJECT) \
	FIELDASSIST_LLM_PROVIDER=$(or $(LLM),recorded) \
	docker compose -p $(E2E_PROJECT) -f compose.e2e.yml
# Jobs for `make ci-local`, e.g. JOBS="lint unit" (empty = all four, in order)
JOBS ?=

.PHONY: help setup run check lab lint format openapi docker-build docker-run acl-up acl-down acl-logs \
	db-up db-down db-psql index eval-retrieval eval record redis-up redis-down redis-cli \
	demo-vision demo-voice demo-cache cache-invalidate webrtc-check record-multimodal \
	test-all test-unit test-integration snapshot ci-local e2e-up e2e-demo e2e-down e2e-logs \
	live-check live-tests cost e2e-cost rack-eval scorecard

help: ## Show this list of commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-15s %s\n", $$1, $$2}'

setup: ## Install Python packages into .venv (run once)
	uv sync --locked

run: ## Start the API on http://localhost:8000 and log to api.log (LLM=gemini: live; PORT=8001)
	$(LIVE_ENV) uv run fastapi dev app/main.py --host $(BIND_HOST) --port $(PORT) 2>&1 | tee $(LOG)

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
	uv run pytest tests/test_contracts.py --update-snapshot -q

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

docker-run: ## Run the image on the course network, as fielddx-class5:8000 (Ctrl+C stops it)
	docker run --rm --name fielddx-class$(CLASS) --network $(COURSE_NETWORK) \
		-e FIELDASSIST_DATABASE_URL -e FIELDASSIST_REDIS_URL -e FIELDASSIST_ACL_BASE_URL \
		fielddx-class$(CLASS)

acl-up: ## Start the mock C# ACL (mock-acl:8080 on the course network)
	$(COMPOSE) up -d --build mock-acl
	@for i in $$(seq 1 30); do curl -sf $(ACL_URL)/acl/v1/health >/dev/null \
		&& echo "✔ The mock C# ACL answers at $(ACL_URL)" && exit 0; sleep 1; done; \
	echo "✘ The mock C# ACL did not answer within 30 s. See make acl-logs"; exit 1

acl-down: ## Stop the mock C# ACL
	$(COMPOSE) stop mock-acl

acl-logs: ## Follow the mock C# ACL logs
	$(COMPOSE) logs -f mock-acl

db-up: ## Start Postgres + pgvector (pgvector:5432 on the course network) and wait until it is ready
	$(COMPOSE) up -d --wait pgvector

db-down: ## Stop Postgres (the data stays in the pgvector-data volume)
	$(COMPOSE) stop pgvector

db-psql: ## Open a SQL prompt in the knowledge database
	$(COMPOSE) exec pgvector psql -U course -d knowledge

index: ## Build/refresh the knowledge index (EMBEDDER=precomputed|local|gemini; ARGS=--full re-embeds all)
	uv run python -m app.ingest.build --embedder $(EMBEDDER) $(ARGS)

eval-retrieval: ## Score retrieval on the golden set (hit@5, MRR); ARGS=--no-filter for no filters
	uv run python -m app.eval.retrieval_eval $(ARGS)

eval: ## Score /diagnose on the golden set (LLM=gemini: on the live model, about 2 cents)
	$(LIVE_ENV) uv run python -m app.eval.rag_eval $(ARGS)

record: ## (trainer only) Refresh data/recordings/rag with live Gemini answers (needs a key)
	@test -f app/eval/record.py || (echo "make record is for the trainer: the recordings ship with the course." && exit 1)
	uv run python -m app.eval.record

redis-up: ## Start Redis 8 (redis:6379 on the course network) and wait until it is ready (the answer cache)
	$(COMPOSE) up -d --wait redis

redis-down: ## Stop Redis (cached answers are lost: it is only a cache)
	$(COMPOSE) stop redis

redis-cli: ## Open a Redis prompt (try: FT.INFO fielddx-cache-idx, KEYS fielddx:cache:*)
	$(COMPOSE) exec redis redis-cli

demo-vision: ## Rack-check every photo in data/images and compare with labels.json (API running)
	uv run python -m scripts.demo_vision --server http://localhost:$(PORT)

demo-voice: ## Ask the voice clips CLIPS="..." over the WebSocket; TTS=0 text only, TENANT=... (API running)
	uv run python -m scripts.demo_voice $(CLIPS) --server ws://localhost:$(PORT) --tts $(TTS) $(if $(TENANT),--tenant $(TENANT)) $(if $(OUT),--out $(OUT))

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
	@echo "✔ The assistant is up as $(E2E_PROJECT)-api:8000 on the course network. Next: make e2e-demo"

e2e-demo: ## Run the end-to-end scenario against `make e2e-up` (LLM=gemini: the live checks)
	uv run python -m scripts.e2e_demo --server $(SERVER) $(if $(filter gemini,$(LLM)),--live,)

e2e-logs: ## Follow the API logs of the end-to-end stack (and the mock C# ACL's, with ACL=mock)
	$(E2E) $(E2E_ACL) logs -f api $(if $(E2E_ACL),mock-acl,)

e2e-down: ## Stop the end-to-end stack and delete its data (it is all throwaway)
	$(E2E) --profile acl down -v --remove-orphans

live-check: ## Check your key in .env works, for free (no answer is generated)
	uv run python -m scripts.live_check

live-tests: ## Lab 5.2: the rack tests on the live model (needs the key; about half a cent)
	uv run pytest -m live -v

cost: ## Lab 5.3: what the live calls in api.log cost, by kind (LOG=... for another file)
	uv run python -m app.eval.cost_report $(LOG)

e2e-cost: ## Lab 5.3: what the end-to-end stack's live calls cost
	$(E2E) logs --no-color --no-log-prefix api | uv run python -m app.eval.cost_report -

rack-eval: ## Lab 5.4: score the rack check on the 13 test photos (LLM=gemini: live, about 2 cents)
	$(LIVE_ENV) uv run python -m app.eval.rack_eval $(ARGS)

scorecard: ## Lab 5.4: photos and chat answers, recorded vs live, and cost: writes scorecard.md
	uv run python -m scripts.scorecard $(ARGS)
