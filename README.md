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

Progress by stage is in [STATUS.md](STATUS.md).

![Radar dashboard](docs/screenshots/dashboard.png)

<!-- TODO: add docs/screenshots/dashboard.png (top leads, funnel) -->

![Telegram digest](docs/screenshots/telegram-digest.png)

<!-- TODO: add docs/screenshots/telegram-digest.png (daily digest with Take / Not ours buttons) -->

![Airtable CRM](docs/screenshots/airtable.png)

<!-- TODO: add docs/screenshots/airtable.png (Leads table after a sync) -->

## How it works

- **Source:** JobTech JobSearch (Sweden, open data, no key). DOU, work.ua and robota.ua are not built:
  no usable official API, or no consent to use them for lead generation.
- **Pipeline (Python, FastAPI):** normalize → dedup → aggregate by company → drop non-clients → enrich →
  rules + LLM scoring. ROI is computed in Python from the profile; the LLM only scores, explains and drafts.
- **Orchestration (n8n):** schedule, Airtable sync, Telegram digest with "Take / Not ours" buttons, error alerts.
- **Storage:** Postgres is the source of truth. Airtable is the CRM front.
- **Dashboard (React):** funnel, top leads with ROI, signals by country and source, LLM cost.
- **MCP server:** ask the lead base questions in plain language from Claude.

Details: [docs/architecture.md](docs/architecture.md) · decisions: [docs/adr/](docs/adr/) ·
LLM cost: [docs/cost.md](docs/cost.md)

## Quick start

```bash
make env       # creates the local env file with random secrets; add ANTHROPIC_API_KEY to it
make install
make up        # postgres, n8n (localhost:5678), api (localhost:8000)
make test lint
```

A run is two API calls, which the n8n daily workflow makes for you ([docs/api.md](docs/api.md)):
`POST /api/runs` with `kind: collect`, then `kind: process`. After changing `profiles/robomate.yaml`
(exclusion rules, ROI limits), `make reprocess` re-scores the stored companies with no JobTech calls and no
site fetches.

### Using OpenAI instead of Claude

Claude is the default. To switch, set these in the env file and restart the API:

```
LLM_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=<model id>
LLM_PRICE_INPUT_USD=<USD per million input tokens>
LLM_PRICE_OUTPUT_USD=<USD per million output tokens>
```

Both providers sit behind one `LLMClient` interface and return the same Pydantic structured output. OpenAI has
no built-in price table, so the two prices are required; every call is still costed and checked against
`LLM_MONTHLY_BUDGET_USD`.

## What works and what does not

- Works: collect → aggregate → enrich → score → ROI → draft, idempotent runs, a read-only MCP server, a
  dashboard, an Airtable CRM front and a Telegram digest with feedback buttons.
- Non-clients (contact centres, BPO, staffing and recruiting firms, the public sector) are flagged `excluded`
  with a reason, kept in the database and hidden everywhere else
  ([ADR 0008](docs/adr/0008-exclude-non-clients-and-cap-roi.md)).
- ROI is an estimate: a role counts once, one ad counts at most 5 positions, and a company stops at $12,000 a
  month. Salaries and automation shares are our assumptions in the profile, not measurements.
- One live source (Sweden). Poland and Ukraine have none yet.
- Exclusion works on the employer name only: JobTech ads carry no industry or SNI code.
- Drafts are never sent. The first email is written from public facts only, and a human reviews it.

## Data and privacy

- Company-level data and public corporate contacts only (info@, sales@, phone, contact form).
  No personal data of employees or recruiters.
- Outreach emails are drafts. Nothing is sent automatically.
- Sources are used within their robots.txt and terms, with polite rate limits.
- The repo holds no keys and no real lead data. Tests use synthetic fixtures.

## Ask Claude about your leads

Lead Radar ships a read-only [MCP](https://modelcontextprotocol.io) server, so Claude can answer questions
about the lead base in plain language. It connects as `lead_radar_ro`, a SELECT-only Postgres role, and runs
every call in a read-only transaction. It cannot change data or send anything.

| Tool                                                          | Returns                                                                                         |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| `search_leads(query?, country?, min_score?, service?, limit)` | Leads, best score first, as `GET /api/leads`                                                    |
| `get_lead(id)`                                                | Reasons, company facts, job postings, feedback and the outreach draft, as `GET /api/leads/{id}` |
| `stats()`                                                     | Funnel, signals by source and country, LLM cost and last runs, as `GET /api/stats`              |

The server needs Postgres from `make up`. `scripts/mcp-lead-radar.sh` builds `DATABASE_URL` for
`lead_radar_ro` from `.env` and sets the profile path, so no password goes into a client config.

### Claude Code

The repo's `.mcp.json` registers it as `lead-radar`; approve it in `/mcp`. From another directory:

```bash
claude mcp add lead-radar -- bash /path/to/lead-radar/scripts/mcp-lead-radar.sh
```

### Claude Desktop

Add to `claude_desktop_config.json` (Settings → Developer → Edit Config) and restart Claude Desktop:

```json
{
  "mcpServers": {
    "lead-radar": {
      "command": "bash",
      "args": ["/path/to/lead-radar/scripts/mcp-lead-radar.sh"]
    }
  }
}
```

### Streamable HTTP

`make mcp` serves it at `http://127.0.0.1:8001/mcp`:

```bash
claude mcp add --transport http lead-radar http://127.0.0.1:8001/mcp
```

### Try asking

- "Which Swedish companies scored 70 or more, and what would we automate for each?"
- "Show me the lead for the best document-processing match: why it scored high, which roles it is hiring for,
  and the outreach draft."
- "How much have we spent on the LLM this month against the budget, and how many hot leads did that buy?"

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

CI (GitHub Actions) lints and tests the API, scripts and dashboard, checks the n8n workflows, scans for
secrets and builds the images without pushing them. A passing run on `master` deploys; see
[docs/deploy.md](docs/deploy.md#6-cicd).

n8n workflows are versioned in `n8n/workflows/` as sanitized JSON. `make n8n-export` strips credential
ids, pinned data and instance ids, and `make n8n-import` loads them into a local instance.
