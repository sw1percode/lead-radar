# API contract

The REST API that n8n and the dashboard call, and that the MCP server mirrors. Shapes here are binding:
change this file first, then the code.

## Conventions

- Every endpoint is under `/api`, because the tunnel routes `useleadradar.dev/api/*` to the API unchanged
  (ADR 0005). `GET /health` stays at the root for Docker only and is not routed publicly.
- The dashboard calls relative `/api/...`: same origin in prod, a Vite dev proxy to `127.0.0.1:8000`
  locally. There is no CORS.
- n8n calls `http://api:8000/api/...` over the compose network.
- JSON, `snake_case` keys. Timestamps are ISO 8601 with an offset (`2026-12-06T06:00:00Z`). Money is a JSON
  number in USD. Missing values are `null`, never omitted.
- `GET` is public. `POST` needs `Authorization: Bearer <API_TOKEN>`.
- Lists return `{"items": [...], "total": <int>}` and take `limit` (default 50, max 200) and `offset`.
- Errors use FastAPI's shape, `{"detail": ...}`:

| Status | When |
|---|---|
| 401 | `POST` without a valid token |
| 404 | Unknown id |
| 409 | A run of the same kind is already running |
| 422 | Invalid parameters or body |
| 503 | Database unavailable |

## Enums

| Name | Values |
|---|---|
| `source` | `dou`, `jobtech`, `work_ua`, `robota_ua` |
| `run_kind` | `collect`, `process` |
| `run_status` | `running`, `succeeded`, `failed` |
| `verdict` | `take`, `not_ours` |
| `channel` | `telegram`, `airtable`, `dashboard` |
| `llm_purpose` | `extraction`, `scoring`, `outreach` |

## Runs

`collect` fetches new postings from the profile's sources. `process` normalizes, dedups, aggregates,
enriches and scores whatever is new. n8n runs them in that order.

### `POST /api/runs`

```json
{"kind": "collect", "idempotency_key": "collect-2026-12-06"}
```

`process` also takes `"stored_only": true` (default `false`): no site fetches, only stored enrichments and cached
scores are used. `make reprocess` sends it to re-score stored companies after a profile change.

Runs synchronously and returns the run when it ends. A run that fails is still `200` with
`status: "failed"`; n8n branches on `status`.

- Same key, run `succeeded`: returns the stored run, does nothing.
- Same key, run `failed`: runs again under the same id.
- Same key, other `kind`: `422`.
- Any run of this kind `running`: `409`.

```json
{
  "id": 17,
  "kind": "collect",
  "idempotency_key": "collect-2026-12-06",
  "status": "succeeded",
  "stats": {"fetched": 120, "new_signals": 34},
  "error": null,
  "started_at": "2026-12-06T06:00:00Z",
  "finished_at": "2026-12-06T06:01:12Z"
}
```

`stats` keys by kind: `collect` → `fetched`, `new_signals`; `process` → `routine_signals`,
`companies_touched` (clients only), `excluded`, `enriched`, `scored`, `skipped`, `llm_calls`. Counts are integers.

### `GET /api/runs`

Newest first. Filters: `kind`, `status`. Items are runs as above.

### `GET /api/runs/{id}`

One run.

## Leads

A lead is a company with at least one routine signal.

### `GET /api/leads`

Sorted by `score` descending, unscored last, then `latest_signal_at` descending.

| Param | Meaning |
|---|---|
| `min_score` | `score >= min_score`; excludes unscored |
| `country` | ISO alpha-2, e.g. `SE` |
| `source` | Has at least one signal from this source |
| `verdict` | `take`, `not_ours`, or `none` for leads without feedback |
| `scored_since` | Scored at or after this time (Telegram digest) |
| `changed_since` | `changed_at` at or after this time (Airtable sync) |

```json
{
  "items": [
    {
      "company_id": 42,
      "name": "Nordfrakt AB",
      "country": "SE",
      "org_number": "5560000002",
      "city": "Göteborg",
      "domain": "nordfrakt.se",
      "score": 84,
      "service": "Document processing",
      "roi_monthly_usd": 3200.0,
      "signal_count": 4,
      "routine_signal_count": 3,
      "sources": ["jobtech"],
      "latest_signal_at": "2026-12-05T09:30:00Z",
      "scored_at": "2026-12-06T06:03:40Z",
      "verdict": null,
      "changed_at": "2026-12-06T06:03:40Z"
    }
  ],
  "total": 1
}
```

`org_number` (Swedish orgnr, the Airtable upsert key) and `city` may be `null`.
`roi_monthly_usd` is an estimate (unique roles, capped per ad and per company; ADR 0008), not a quote.
Companies flagged as non-clients (contact centres, staffing, public sector) are not listed.
`score`, `service`, `roi_monthly_usd` and `scored_at` come from the latest score and are `null` until the
company is scored. `verdict` is the latest feedback. `changed_at` is the latest of the company's update,
its latest score and its latest feedback.

### `GET /api/leads/{company_id}`

A lead summary plus:

```json
{
  "reasons": ["3 open order-processing roles", "Invoices handled by hand per the careers page"],
  "outreach_draft": "Hi Nordfrakt team, ...",
  "model": "claude-sonnet-5-5",
  "enrichment": {
    "website": "https://nordfrakt.se",
    "facts": {
      "summary": "Freight forwarder serving Nordic retailers.",
      "industry": "Logistics",
      "size": "50-200",
      "public_contacts": ["info@nordfrakt.se"]
    },
    "fetched_at": "2026-12-06T06:02:10Z"
  },
  "signals": [
    {
      "id": 901,
      "source": "jobtech",
      "title": "Orderhandläggare",
      "url": "https://arbetsformedlingen.se/platsbanken/annonser/12345",
      "location": "Göteborg",
      "posted_at": "2026-12-05T09:30:00Z",
      "is_routine": true
    }
  ],
  "feedback": [{"verdict": "take", "channel": "telegram", "created_at": "2026-12-06T08:15:00Z"}]
}
```

`enrichment` is `null` until enriched. Every key in `facts` may be `null`. `public_contacts` holds
company addresses only (`info@`, `sales@`, phone, form URL), never a person's. `signals` are newest first,
`feedback` newest first.

## Feedback

### `POST /api/feedback`

```json
{"company_id": 42, "verdict": "take", "channel": "telegram", "external_id": "cbq-8812736"}
```

`external_id` makes it idempotent: the Telegram callback query id, the Airtable record id plus its change
time, or a UUID from the dashboard. `201` with the stored row when new, `200` with the existing row when
`(channel, external_id)` was seen before. `404` for an unknown company.

```json
{"id": 5, "company_id": 42, "verdict": "take", "channel": "telegram", "external_id": "cbq-8812736",
 "created_at": "2026-12-06T08:15:00Z"}
```

## Stats

### `GET /api/stats`

Everything the dashboard's overview needs in one call.

```json
{
  "agency": "Robomate",
  "hot_threshold": 70,
  "funnel": {
    "signals": 340,
    "routine_signals": 128,
    "companies": 61,
    "enriched": 40,
    "scored": 40,
    "hot": 12,
    "taken": 3
  },
  "signals_by_source": [{"source": "jobtech", "count": 340}],
  "signals_by_country": [{"country": "SE", "count": 340}],
  "llm_cost": {
    "month_usd": 1.84,
    "budget_usd": 10.0,
    "by_purpose": [{"purpose": "scoring", "calls": 40, "cost_usd": 0.92}],
    "by_day": [{"date": "2026-12-06", "cost_usd": 0.31}]
  },
  "last_runs": {"collect": null, "process": null}
}
```

`hot` counts leads with `score >= hot_threshold` (from the profile). `by_day` covers the current month.
`last_runs` holds the latest run of each kind, or `null`.

## MCP server

Read-only. Its tools return the same shapes as `GET /api/leads`, `GET /api/leads/{company_id}` and
`GET /api/stats`, and connect as the SELECT-only role `lead_radar_ro`.
