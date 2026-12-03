#!/usr/bin/env bash
# Export all workflows from the local n8n container, sanitize them into n8n/workflows/.
set -euo pipefail
cd "$(dirname "$0")/.."

tmp="n8n/.export"
rm -rf "$tmp" && mkdir -p "$tmp"

docker compose exec -T n8n sh -c 'rm -rf /tmp/export && n8n export:workflow --all --separate --output=/tmp/export/'
docker compose cp n8n:/tmp/export/. "$tmp/"

shopt -s nullglob
files=("$tmp"/*.json)
if (( ${#files[@]} == 0 )); then
  echo "No workflows exported." >&2
  exit 1
fi

python3 scripts/n8n_sanitize.py --out-dir n8n/workflows "${files[@]}"
rm -rf "$tmp"
echo "Exported ${#files[@]} workflow(s) to n8n/workflows/ (sanitized). Review with: git diff n8n/workflows"
