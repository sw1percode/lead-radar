# Lead Radar — common tasks. Run `make help` for the list.
SHELL := /bin/bash
COMPOSE := docker compose
# scripts/ shares the API's locked toolchain, so ruff, mypy and pytest have one version everywhere.
API := cd api &&
DASH := cd dashboard &&

.DEFAULT_GOAL := help
.PHONY: help env install up down logs ps test test-scripts test-api test-dash lint lint-scripts lint-api lint-dash \
	build-dash fmt check-integrations airtable-schema mcp n8n-export n8n-import deploy reprocess

help: ## Show available targets
	@grep -E '^[a-z0-9-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example with random local secrets (refuses to overwrite)
	@./scripts/init-env.sh

install: ## Install API and dashboard dependencies from the lockfiles
	$(API) uv sync --locked
	$(DASH) pnpm install --frozen-lockfile

up: ## Build and start postgres, n8n, migrations and the api (detached, waits for health)
	$(COMPOSE) up -d --build --wait

down: ## Stop all services (volumes are kept)
	$(COMPOSE) down

logs: ## Tail recent logs (s=<service> to filter)
	$(COMPOSE) logs --tail 100 $(s)

ps: ## Show service status
	$(COMPOSE) ps

test: test-scripts test-api test-dash ## Run all tests

test-scripts: ## Test the repo scripts and Claude Code hooks
	$(API) uv run pytest ../scripts/tests -o pythonpath=../scripts

test-api: ## Test the API
	$(API) uv run pytest

test-dash: ## Test the dashboard
	$(DASH) pnpm test

lint: lint-scripts lint-api lint-dash ## Lint and typecheck everything

lint-scripts: ## Lint and typecheck the repo scripts
	$(API) uv run ruff check ../scripts && uv run ruff format --check ../scripts && uv run mypy ../scripts

lint-api: ## Lint and typecheck the API
	$(API) uv run ruff check . && uv run ruff format --check . && uv run mypy

lint-dash: ## Lint, format-check and typecheck the dashboard
	$(DASH) pnpm lint && pnpm format:check && pnpm typecheck

build-dash: ## Build the dashboard
	$(DASH) pnpm build

fmt: ## Auto-format everything
	$(API) uv run ruff format . ../scripts && uv run ruff check --fix . ../scripts
	$(DASH) pnpm format

check-integrations: ## Check the Anthropic, Airtable and Telegram credentials in .env (prints no secrets)
	python3 scripts/check_integrations.py

airtable-schema: ## Create the Airtable Leads table if it is missing (prints no secrets)
	python3 scripts/airtable_schema.py

mcp: ## Run the read-only MCP server over HTTP at 127.0.0.1:8001/mcp (needs make up)
	./scripts/mcp-lead-radar.sh --transport http

n8n-export: ## Export workflows from local n8n, sanitize into n8n/workflows/
	./scripts/n8n-export.sh

n8n-import: ## Import n8n/workflows/*.json into local n8n
	./scripts/n8n-import.sh

reprocess: ## Re-score stored companies with the current profile (no JobTech calls, no site fetches)
	./scripts/reprocess.sh

deploy: ## Build, sync and start the prod stack on DEPLOY_HOST (see docs/deploy.md)
	./scripts/deploy.sh
