## Ask Claude about your leads

Lead Radar ships a read-only [MCP](https://modelcontextprotocol.io) server, so Claude can answer questions
about the lead base in plain language. It connects as `lead_radar_ro`, a SELECT-only Postgres role, and runs
every call in a read-only transaction. It cannot change data or send anything.

| Tool | Returns |
|---|---|
| `search_leads(query?, country?, min_score?, service?, limit)` | Leads, best score first, as `GET /api/leads` |
| `get_lead(id)` | Reasons, company facts, job postings, feedback and the outreach draft, as `GET /api/leads/{id}` |
| `stats()` | Funnel, signals by source and country, LLM cost and last runs, as `GET /api/stats` |

The server needs Postgres from `make up` and two settings: `DATABASE_URL` with the `lead_radar_ro` password
from `.env`, and `PROFILE_PATH` (relative to `api/`).

### Claude Code

```bash
claude mcp add lead-radar \
  -e DATABASE_URL=postgresql://lead_radar_ro:<POSTGRES_RO_PASSWORD>@127.0.0.1:5432/lead_radar \
  -e PROFILE_PATH=../profiles/robomate.yaml \
  -- uv run --directory /path/to/lead-radar/api python -m lead_radar.mcp
```

### Claude Desktop

Add to `claude_desktop_config.json` (Settings → Developer → Edit Config) and restart Claude Desktop:

```json
{
  "mcpServers": {
    "lead-radar": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/lead-radar/api", "python", "-m", "lead_radar.mcp"],
      "env": {
        "DATABASE_URL": "postgresql://lead_radar_ro:<POSTGRES_RO_PASSWORD>@127.0.0.1:5432/lead_radar",
        "PROFILE_PATH": "../profiles/robomate.yaml"
      }
    }
  }
}
```

### Streamable HTTP

For a client that connects over HTTP instead of starting a process, run the server on its own and point the
client at `http://127.0.0.1:8001/mcp`:

```bash
cd api && DATABASE_URL=... PROFILE_PATH=../profiles/robomate.yaml uv run python -m lead_radar.mcp --transport http
```

```bash
claude mcp add --transport http lead-radar http://127.0.0.1:8001/mcp
```

### Try asking

- "Which Swedish companies scored 70 or more, and what would we automate for each?"
- "Show me the lead for the best document-processing match: why it scored high, which roles it is hiring for,
  and the outreach draft."
- "How much have we spent on the LLM this month against the budget, and how many hot leads did that buy?"
