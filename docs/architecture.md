# Architecture

Lead Radar turns public hiring signals into scored B2B leads for an automation agency.
A company hiring for routine, automatable roles (operators, order processing, data entry,
document handling, admin, content ops) is treated as buying intent.

```mermaid
flowchart LR
  subgraph Sources
    DOU[DOU RSS]
    WUA[work.ua]
    RUA[robota.ua]
    JT[JobTech JobSearch API<br/>SE]
  end

  subgraph API["API (Python, FastAPI)"]
    CON[Connectors] --> NORM[Normalize + dedup]
    NORM --> AGG[Aggregate by company]
    AGG --> ENR[Website enrichment]
    ENR --> SCORE[Rules + LLM scoring<br/>ROI, outreach draft]
  end

  Sources --> CON
  API <--> PG[(Postgres<br/>source of truth)]

  N8N[n8n<br/>schedule, routing, alerts] -->|POST /runs| API
  N8N -->|changed records, batches of 10| AT[Airtable CRM]
  N8N -->|daily digest| TG[Telegram]
  TG -->|Take / Not ours| N8N
  N8N -->|feedback| API

  DASH[React dashboard] --> API
  MCP[MCP server] --> PG
  LLM[Claude / OpenAI] <--> SCORE
```

## Responsibilities

| Component | Owns | Why here |
|---|---|---|
| n8n | Schedule, routing, Airtable sync, Telegram digest and buttons, error workflow | Business users can see and change it without code |
| API | Connectors, normalization, dedup, enrichment, scoring, ROI, REST, MCP | Needs tests, types and versioned logic |
| Postgres | Signals, companies, scores, runs, LLM cost, feedback | Idempotency, history, cheap queries |
| Airtable | CRM front: Companies, Signals, Runs | Familiar UI for sales; free plan has 1,000 API calls/month |
| Dashboard | Funnel, top leads with ROI, signals by country/source, LLM cost | One-screen overview for the agency |

## Key flows

1. **Collect.** n8n triggers a run. Each connector fetches new postings politely (official API/RSS first,
   rate-limited, identified User-Agent) and stores raw signals idempotently.
2. **Process.** Signals are normalized, deduplicated and grouped by company. Several routine-role openings
   at one company stack into a stronger signal.
3. **Enrich and score.** Public company pages are fetched with a page cap and robots.txt respected. An LLM
   extracts structured facts. Rules plus the LLM produce a 0–100 score with reasons, a matching agency service,
   a money ROI estimate and a draft first email. Drafts are never sent automatically.
4. **Deliver.** Changed companies sync to Airtable. The top leads go to Telegram, where "Take" or "Not ours"
   updates both stores and feeds score calibration.

## Deployment

One Docker Compose project on an arm64 Oracle VM shared with another project. The only way in is Lead
Radar's own Cloudflare Tunnel: `useleadradar.dev` serves the dashboard and its `/api`,
`n8n.useleadradar.dev` is behind Cloudflare Access, and `hooks.useleadradar.dev` routes only `/webhook/`
to n8n. No host ports are published. See [ADR 0005](adr/0005-cloudflare-tunnel-deploy.md).

## Decisions

See [adr/](adr/). Agency-specific parameters live in `profiles/<agency>.yaml`, so the same pipeline serves
another agency without code changes.
