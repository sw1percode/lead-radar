---
name: n8n-workflow
description: How Lead Radar builds, versions and imports n8n workflows — conventions for names, errors, retries and idempotency. Use when creating or changing any n8n workflow.
---

## Lifecycle
1. **Build in the local instance** (`make up`, http://localhost:5678) through the n8n MCP tools.
   Keep logic out of Code nodes: anything that needs a test belongs in the API; n8n calls it over HTTP.
2. **Export and sanitize:** `make n8n-export`. Workflows land in `n8n/workflows/<slug>.json` without
   credential ids, pinData, instance id or public webhook hosts. Review with `git diff n8n/workflows`.
3. **Import elsewhere:** `make n8n-import` (ids are kept, so re-import updates instead of duplicating).
   Credentials are relinked by name, so create them in the target instance under the same names.

## Conventions
- **Names:** `LR · <Purpose>`, e.g. `LR · Daily pipeline`, `LR · Telegram decisions`, `LR · Error handler`.
  Node names describe the action: `Start run`, `Sync changed companies`, not `HTTP Request1`.
- **Credentials:** `Lead Radar API` (header auth, `Authorization: Bearer <API_TOKEN>`), `Airtable`,
  `Telegram`. Never put a token in a node parameter or expression.
- **API base URL:** `http://api:8000` inside Docker; `api` is in `N8N_SSRF_ALLOWED_HOSTNAMES`.
- **Error workflow:** every workflow sets `LR · Error handler` as its error workflow. It sends a short
  Telegram alert (workflow, node, error, execution link) and records the failure via the API.
- **Retries:** HTTP and Airtable nodes use *Retry on fail*, 3 tries, 5 s apart. Telegram sends do not
  retry blindly; they rely on idempotency instead.
- **Idempotency:** every mutating API call sends `Idempotency-Key`:
  - scheduled runs: `<workflow-slug>:<YYYY-MM-DD>`;
  - Telegram buttons: the `callback_query.id`;
  - Airtable sync: the run id plus the batch index.
  The API treats a repeated key as a no-op and returns the original result.
- **Airtable budget:** only changed records, batches of 10, one sync per run. Never loop single-record calls.
- **Schedule:** in the instance timezone (`GENERIC_TIMEZONE=Europe/Kyiv`). Write cron in the node notes.
