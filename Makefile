# Lead Radar — common tasks. Run `make help` for the list.
SHELL := /bin/bash
COMPOSE := docker compose
API := cd api &&
DASH := cd dashboard &&
SCRIPTS_PYTEST := uv run --no-project --python 3.12 --with pytest -- pytest -o pythonpath=scripts

.DEFAULT_GOAL := help
.PHONY: help env up down logs ps test lint fmt typecheck seed-demo pipeline n8n-export n8n-import deploy

help: ## Show available targets
	@grep -E '^[a-z0-9-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example with random local secrets (refuses to overwrite)
	@./scripts/init-env.sh

up: ## Build and start postgres, n8n, api (detached, waits for health)
	$(COMPOSE) up -d --build --wait

down: ## Stop all services (volumes are kept)
	$(COMPOSE) down

logs: ## Tail recent logs (s=<service> to filter)
	$(COMPOSE) logs --tail 100 $(s)

ps: ## Show service status
	$(COMPOSE) ps

test: ## Run all tests
	$(SCRIPTS_PYTEST) scripts/tests
	$(API) uv run pytest
	$(DASH) pnpm test

lint: ## Lint + typecheck everything
	uvx ruff check scripts && uvx ruff format --check scripts
	$(API) uv run ruff check . && uv run ruff format --check . && uv run mypy
	$(DASH) pnpm lint && pnpm typecheck

fmt: ## Auto-format API and dashboard
	$(API) uv run ruff format . && uv run ruff check --fix .
	$(DASH) pnpm format

typecheck: ## Typecheck only
	$(API) uv run mypy
	$(DASH) pnpm typecheck

seed-demo: ## Load synthetic demo data (stage 2+)
	@echo "seed-demo: not implemented yet (stage 2)" && exit 1

pipeline: ## Run one collect -> process pass locally (stage 7+)
	@echo "pipeline: not implemented yet (stage 7)" && exit 1

n8n-export: ## Export workflows from local n8n, sanitize into n8n/workflows/
	./scripts/n8n-export.sh

n8n-import: ## Import n8n/workflows/*.json into local n8n
	./scripts/n8n-import.sh

deploy: ## Deploy to the Oracle VM (stage 12)
	@echo "deploy: not implemented yet (stage 12)" && exit 1
