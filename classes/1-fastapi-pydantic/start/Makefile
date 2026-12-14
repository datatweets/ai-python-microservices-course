# Day 1: FastAPI & Pydantic. Type `make help` to see every command.
CLASS := 1
# The course repo's docker-compose.yml: found from classes/N/start in the course repo, and
# from solutions/day-N in the trainer repo (the course repo is a sibling).
COMPOSE_FILE ?= $(firstword $(wildcard ../../../docker-compose.yml \
	../../../ai-python-microservices-course/docker-compose.yml) ../../../docker-compose.yml)
COMPOSE ?= docker compose -f $(COMPOSE_FILE)
# Port for `make run` and `make docker-run`. Port busy? Try: make run PORT=8001
PORT ?= 8000
BIND_HOST ?= 127.0.0.1

.PHONY: help setup run check lab lint format openapi docker-build docker-run acl-up acl-down acl-logs

help: ## Show this list of commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-13s %s\n", $$1, $$2}'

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

acl-up: ## Start the mock C# ACL (mock-acl:8080 on the course network)
	$(COMPOSE) up -d --build mock-acl

acl-down: ## Stop the mock C# ACL
	$(COMPOSE) stop mock-acl

acl-logs: ## Follow the mock C# ACL logs
	$(COMPOSE) logs -f mock-acl
