# Lead Radar — status

Legend: ⬜ todo · 🟡 in progress · ✅ done

| # | Stage | Status |
|---|-------|--------|
| 1 | Scaffold: uv project, ruff, pytest, docker-compose (postgres, n8n, api), `.env.example`, Makefile | ✅ |
| 2 | Domain models + DB schema (companies, signals, enrichments, scores, runs, feedback) + migrations | 🟡 |
| 3 | Connectors: DOU RSS, JobTech JobSearch (SE), work.ua, robota.ua (ToS/robots check first) | 🟡 |
| 4 | Normalization, dedup, company aggregation, routine-role rules filter | ⬜ |
| 5 | Website enrichment (public pages, robots-aware, page cap) + LLM extraction | ⬜ |
| 6 | LLM layer (Claude + OpenAI adapters, cost tracking) + scoring, ROI, outreach draft, `profiles/robomate.yaml` | ⬜ |
| 7 | REST API for n8n/dashboard: collect, process, leads, feedback; idempotent runs | ⬜ |
| 8 | Airtable base schema + batched sync of changed records | ⬜ |
| 9 | n8n workflows (JSON in repo): schedule pipeline, Telegram digest + buttons, error workflow | ⬜ |
| 10 | React "Radar" dashboard | ⬜ |
| 11 | MCP server over the lead base | ⬜ |
| 12 | Deploy to Oracle VM via our own Cloudflare Tunnel (useleadradar.dev, n8n behind Access, hooks host for /webhook only; `zarko` untouched), real run, README (EN), Loom script (UA) | ⬜ |

## Decisions log
- 2026-12-03: architecture and scope fixed (see CLAUDE.md).
- 2026-12-04: API image pinned to `python:3.12.16-slim-trixie`; uv is copied in as a single binary.
- 2026-12-04: Adzuna dropped, since its terms forbid lead generation; the EU source is JobTech JobSearch (SE).
  See [ADR 0004](docs/adr/0004-drop-adzuna-use-jobtech.md).
- 2026-12-04: deploy through a dedicated Cloudflare Tunnel instead of Caddy; no open ports, `zarko` untouched.
  See [ADR 0005](docs/adr/0005-cloudflare-tunnel-deploy.md).
- 2026-12-04: plain SQL migrations with a small runner and a one-shot `migrate` service; the API and migrations
  connect as `lead_radar_app`, the database owner. See [ADR 0006](docs/adr/0006-plain-sql-migrations.md).
- 2026-12-04: signals keep whitelisted fields only (no raw payloads), since postings carry recruiter contacts.
