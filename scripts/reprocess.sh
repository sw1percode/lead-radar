#!/usr/bin/env bash
# Re-score the stored companies with the current profile: exclusion rules, ROI limits and the scoring prompt.
# No JobTech calls and no site fetches: stored signals, enrichments and cached scores are reused, so only a
# lead whose scoring input changed costs one LLM call. On the server: COMPOSE_FILE=docker-compose.prod.yml.
set -euo pipefail
cd "$(dirname "$0")/.."

key="reprocess-$(date -u +%Y%m%dT%H%M%SZ)"
# The request runs inside the api container, which has the API token; the token never reaches the host shell.
docker compose exec -T api python - "$key" <<'PY'
import json
import os
import sys
import urllib.error
import urllib.request

body = {"kind": "process", "idempotency_key": sys.argv[1], "stored_only": True}
request = urllib.request.Request(
    "http://127.0.0.1:8000/api/runs",
    data=json.dumps(body).encode(),
    headers={"Authorization": f"Bearer {os.environ['API_TOKEN']}", "Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(request, timeout=900) as response:
        run = json.load(response)
except urllib.error.HTTPError as exc:
    sys.exit(f"HTTP {exc.code}: {exc.read().decode()[:300]}")
print(json.dumps({k: run[k] for k in ("id", "status", "stats", "error")}, indent=2))
sys.exit(0 if run["status"] == "succeeded" else 1)
PY
