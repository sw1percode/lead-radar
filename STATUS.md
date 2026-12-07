# Lead Radar — status

Legend: ⬜ todo · 🟡 in progress · ✅ done

| # | Stage | Status |
|---|-------|--------|
| 1 | Scaffold: uv project, ruff, pytest, docker-compose (postgres, n8n, api), `.env.example`, Makefile | ✅ |
| 2 | Domain models + DB schema (companies, signals, enrichments, scores, runs, feedback) + migrations | ✅ |
| 3 | Connectors: DOU RSS, JobTech JobSearch (SE), work.ua, robota.ua (ToS/robots check first) | 🟡 |
| 4 | Normalization, dedup, company aggregation, routine-role rules filter | ✅ |
| 5 | Website enrichment (public pages, robots-aware, page cap) + LLM extraction | ✅ |
| 6 | LLM layer (Claude + OpenAI adapters, cost tracking) + scoring, ROI, outreach draft, `profiles/robomate.yaml` | ✅ |
| 7 | REST API for n8n/dashboard: collect, process, leads, feedback; idempotent runs | ✅ |
| 8 | Airtable base schema + batched sync of changed records | 🟡 |
| 9 | n8n workflows (JSON in repo): schedule pipeline, Telegram digest + buttons, error workflow | 🟡 |
| 10 | React "Radar" dashboard | 🟡 |
| 11 | MCP server over the lead base | ✅ |
| 12 | Deploy to Oracle VM via our own Cloudflare Tunnel (useleadradar.dev, n8n behind Access, hooks host for /webhook only; `zarko` untouched), real run, README (EN), Loom script (UA) | 🟡 |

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
- 2026-12-06: JobTech JobSearch is the only live connector (SE, no key). DOU, work.ua and robota.ua are not built:
  DOU needs a consent check, the other two have no usable official API.
- 2026-12-06: companies are aggregated by `employer.organization_number`; public sector (org number starting with
  "2") and staffing agencies (`exclusion_rules` in the profile) are dropped (since 2026-12-07 flagged, not dropped).
- 2026-12-06: ROI is computed in Python from `profiles/robomate.yaml`; the LLM only scores, explains and drafts.
- 2026-12-06: `LLM_PROVIDER` switches Claude and OpenAI on one `LLMClient` protocol; every call is written to
  `llm_calls` with its cost and checked against `LLM_MONTHLY_BUDGET_USD`.
- 2026-12-06: the Airtable `Leads` table is created by `make airtable-schema` (Meta API); n8n upserts by `Org number`.
- 2026-12-06: n8n workflows live in `n8n/workflows/`; the sanitizer resets the Config node and `make n8n-import`
  fills it from the local environment file.

- 2026-12-07: ROI counts a role once, at most 5 positions per ad, and stops at $12,000 a month per company;
  non-clients (contact centres, BPO, staffing, public sector) are flagged `excluded` with a reason and hidden
  from leads, stats, digest, dashboard and Airtable sync. `make reprocess` re-scores stored companies.
  See [ADR 0008](docs/adr/0008-exclude-non-clients-and-cap-roi.md).
- 2026-12-07: CI covers the API, scripts, dashboard, n8n check, gitleaks and image builds; `deploy.yml` deploys
  a green `master` through the `production` environment (secrets in docs/deploy.md).

## Next steps
- After this change: run `make reprocess` on the server, then remove the excluded companies from Airtable by hand.
- Add the three screenshots to `docs/screenshots/` (README placeholders).
- Set the GitHub secrets and variable from docs/deploy.md section 6 before the first push to `master`.
- Stage 3: write ADR 0007 for the dropped sources (DOU, work.ua, robota.ua); confirm the JobTech licence on the
  official dataset page.
- Stage 8: the Airtable sync is per record (about 450 calls a month); switch to batches of 10 changed records.
- Stage 9: create the n8n credentials (`Lead Radar API`, `Airtable`, `Telegram`) and run the daily workflow once
  live. The Telegram callback needs a public HTTPS webhook (`hooks.useleadradar.dev`), so it works only after deploy.
- Stage 10: check the dashboard against real leads from a running stack.
- Stage 12: deploy, prod run, Loom script (UA).
