# Lead Radar

Finds B2B leads for an AI/RPA automation agency from hiring signals (companies hiring for routine,
automatable roles). Agency profile: `profiles/<name>.yaml`; first one is Robomate.
Progress and stages: @STATUS.md · design: @docs/architecture.md · decisions: `docs/adr/`.

## Architecture (decided; propose changes before diverging)
- n8n: schedule, routing, Airtable sync, Telegram digest + buttons, error workflow. Nothing that needs tests.
- `api/` Python 3.12 + FastAPI: connectors, normalization, dedup, aggregation, enrichment, LLM scoring,
  ROI, outreach drafts, REST for n8n and the dashboard, MCP server.
- Postgres is the source of truth. Airtable is a CRM front: only changed records, batches of 10
  (Free plan = 1,000 API calls/month, so the Airtable MCP is for schema and spot checks only).
- `dashboard/` React + TS + Vite, dark and readable.
- LLM behind one interface (Claude default, OpenAI adapter), Pydantic structured output, cost tracked per run.
- Docker Compose; must run on arm64 (Oracle VM). Public access only through our own Cloudflare Tunnel
  (`useleadradar.dev`): no Caddy, no open 80/443, no host ports in prod. The VM also runs another project,
  `zarko`; never touch its containers, networks, volumes or tunnel. See ADR 0005.

## Data rules
- Company-level data and public corporate contacts only. No personal data of employees or recruiters.
- Outreach emails are drafts only; never auto-send.
- Before a new connector: run `source-researcher` (official API/feed, robots.txt, ToS, rate limits).
  The terms must allow commercial use for lead generation; Adzuna is out for this reason (ADR 0004).
  Each connector is one module with fixture-based tests and no live network.
- Never commit `.env`, keys or real lead data. The repo is public.

## Code
- Professional and concise: small focused functions, early returns, explicit custom exceptions per layer,
  no bare `except`, no speculative abstractions, minimal dependencies.
- Comments only for a why, a non-obvious contract or a gotcha. Never narrate the code.
- Python: type hints, mypy strict, Pydantic v2, pydantic-settings, async httpx, pytest, ruff. Managed with uv.
- TypeScript: strict, oxlint, prettier, vitest.

## Workflow
- One stage from STATUS.md at a time: plan → implement → tests/linters → review (`code-reviewer` agent and
  `quality-review` skill, repeated until clean) → update STATUS.md → ask before committing.
- Never commit or push without explicit approval. Commit messages are one short line with no AI attribution.
  Work on `master` unless told otherwise.
- `make help` lists all tasks; `make lint` and `make test` must be green before asking to commit.
