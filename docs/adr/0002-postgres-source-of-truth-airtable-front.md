# 2. Postgres as source of truth, Airtable as CRM front

Date: 2026-12-03 · Status: accepted

## Context
Sales wants a familiar CRM-like UI. The pipeline needs dedup, idempotent runs, history and metrics.
The Airtable Free plan allows 1,000 API calls per month.

## Decision
Postgres stores everything and is the only place the pipeline reads from.
Airtable is a write-mostly view with Companies, Signals and Runs tables. Only changed records are synced,
in batches of 10 (the Airtable batch limit). Human decisions made in Airtable or Telegram are written back
to Postgres.

## Alternatives
- **Airtable only.** No real dedup or history, and the call budget runs out within days.
- **Postgres only.** Correct, but sales would need a custom UI before day one.

## Consequences
- Sync must track a per-record change marker to stay within the call budget.
- Airtable can be replaced by another CRM by swapping one sync workflow.
