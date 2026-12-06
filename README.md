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

## Ask Claude about your leads

Lead Radar ships a read-only [MCP](https://modelcontextprotocol.io) server, so Claude can answer questions
about the lead base in plain language. It connects as `lead_radar_ro`, a SELECT-only Postgres role, and runs
every call in a read-only transaction. It cannot change data or send anything.

| Tool | Returns |
|---|---|
| `search_leads(query?, country?, min_score?, service?, limit)` | Leads, best score first, as `GET /api/leads` |
| `get_lead(id)` | Reasons, company facts, job postings, feedback and the outreach draft, as `GET /api/leads/{id}` |
| `stats()` | Funnel, signals by source and country, LLM cost and last runs, as `GET /api/stats` |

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

n8n workflows are versioned in `n8n/workflows/` as sanitized JSON. `make n8n-export` strips credential
ids, pinned data and instance ids, and `make n8n-import` loads them into a local instance.
