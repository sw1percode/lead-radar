# 1. n8n for orchestration, Python for logic

Date: 2026-12-03 · Status: accepted

## Context
The product has two audiences. The agency's operators want to change schedules, routing and notifications
themselves. The pipeline logic (parsing, dedup, scoring) must be correct, tested and reviewable.

## Decision
n8n owns orchestration and everything a business user may change: schedule, routing, Airtable sync,
the Telegram digest with buttons, human decisions and the error workflow.
A Python FastAPI service owns all logic that needs tests and exposes it to n8n as a small REST API.

## Alternatives
- **Everything in n8n.** Fast to start, but Code nodes are hard to test, diff and review, and
  parsers and scoring would grow into untestable scripts.
- **Everything in Python (cron + bot).** Fully testable, but every schedule or routing change
  needs a developer, which removes the main benefit for the agency.

## Consequences
- The contract between n8n and the API is explicit (REST, bearer token) and must stay idempotent,
  because n8n retries.
- Workflows are versioned as sanitized JSON in `n8n/workflows/`.
- Two runtimes to deploy; Docker Compose keeps that manageable.
