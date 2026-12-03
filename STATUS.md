# Lead Radar — status

Legend: ⬜ todo · 🟡 in progress · ✅ done

| # | Stage | Status |
|---|-------|--------|
| 1 | Scaffold: uv project, ruff, pytest, docker-compose (postgres, n8n, api), `.env.example`, Makefile | ⬜ |
| 2 | Domain models + DB schema (companies, signals, enrichments, scores, runs, feedback) + migrations | ⬜ |
| 3 | Connectors: DOU RSS, Adzuna (pl, de), JobTech SE, work.ua, robota.ua (ToS/robots check first) | ⬜ |
| 4 | Normalization, dedup, company aggregation, routine-role rules filter | ⬜ |
| 5 | Website enrichment (public pages, robots-aware, page cap) + LLM extraction | ⬜ |
| 6 | LLM layer (Claude + OpenAI adapters, cost tracking) + scoring, ROI, outreach draft, `profiles/robomate.yaml` | ⬜ |
| 7 | REST API for n8n/dashboard: collect, process, leads, feedback; idempotent runs | ⬜ |
| 8 | Airtable base schema + batched sync of changed records | ⬜ |
| 9 | n8n workflows (JSON in repo): schedule pipeline, Telegram digest + buttons, error workflow | ⬜ |
| 10 | React "Radar" dashboard | ⬜ |
| 11 | MCP server over the lead base | ⬜ |
| 12 | Deploy to Oracle VM (Caddy, HTTPS), real run, README (EN), Loom script (UA) | ⬜ |

## Decisions log
- 2026-12-03: architecture and scope fixed (see CLAUDE.md).
