# Lead Radar

Finds B2B leads for an AI/RPA automation agency, with no manual work.

The signal is hiring: a company that is hiring right now for routine, automatable roles (operators,
order processing, data entry, document handling, admin, content ops) is paying people to do work an
automation agency can take over. Lead Radar collects these postings from public job sources, groups them
by company, enriches each company from its public website, and scores it against the agency's profile.
The score comes with an ROI estimate and a draft first email.

The first agency profile is Robomate (AI agents, RPA, document processing,
CRM/ERP integrations; Ukraine and Poland). Agency specifics live in `profiles/<agency>.yaml`, so the same
pipeline serves any agency.

> Status: in development. Progress by stage is in [STATUS.md](STATUS.md).

## How it works

- **Sources:** DOU, work.ua, robota.ua (UA); JobTech JobSearch (SE). Official APIs and feeds come first.
- **Pipeline (Python, FastAPI):** normalize → dedup → aggregate by company → enrich → rules + LLM scoring.
- **Orchestration (n8n):** schedule, Airtable sync, Telegram digest with "Take / Not ours" buttons, error alerts.
- **Storage:** Postgres is the source of truth. Airtable is the CRM front.
- **Dashboard (React):** funnel, top leads with ROI, signals by country and source, LLM cost.
- **MCP server:** ask the lead base questions in plain language from Claude.

Details: [docs/architecture.md](docs/architecture.md) · decisions: [docs/adr/](docs/adr/) ·
LLM cost: [docs/cost.md](docs/cost.md)

## Data and privacy

- Company-level data and public corporate contacts only (info@, sales@, phone, contact form).
  No personal data of employees or recruiters.
- Outreach emails are drafts. Nothing is sent automatically.
- Sources are used within their robots.txt and terms, with polite rate limits.
- The repo holds no keys and no real lead data. Tests use synthetic fixtures.

## Development

Requirements: Docker, [uv](https://docs.astral.sh/uv/), Node LTS with pnpm, make.

```bash
make env             # create .env from .env.example with random local secrets
make install         # API and dashboard dependencies
uv tool install pre-commit@4.7.0 && pre-commit install   # ruff, prettier, gitleaks, n8n sanitizer
make up              # postgres, n8n (localhost:5678), api (localhost:8000/health)
make lint test
make help            # list all targets
```

Dashboard dev server: `cd dashboard && pnpm dev`.

n8n workflows are versioned in `n8n/workflows/` as sanitized JSON. `make n8n-export` strips credential
ids, pinned data and instance ids, and `make n8n-import` loads them into a local instance.
