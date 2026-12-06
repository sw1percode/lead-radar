#!/usr/bin/env bash
# Import n8n/workflows/*.json into the local n8n container.
# Workflows keep their ids, so re-importing updates them instead of creating duplicates.
set -euo pipefail
cd "$(dirname "$0")/.."

shopt -s nullglob
files=(n8n/workflows/*.json)
if (( ${#files[@]} == 0 )); then
  echo "Nothing to import: n8n/workflows/ is empty." >&2
  exit 1
fi

python3 scripts/n8n_sanitize.py --check "${files[@]}"

# Config values (chat id, base id) come from .env and live only in n8n; export resets them.
tmp="n8n/.import"
rm -rf "$tmp"
trap 'rm -rf "$tmp"' EXIT
python3 scripts/n8n_config.py --out-dir "$tmp" "${files[@]}"

docker compose exec -T n8n sh -c 'rm -rf /tmp/import && mkdir -p /tmp/import'
for f in "$tmp"/*.json; do
  docker compose cp "$f" "n8n:/tmp/import/$(basename "$f")"
done
docker compose exec -T n8n n8n import:workflow --separate --input=/tmp/import/
echo "Imported ${#files[@]} workflow(s). Credentials are relinked by name; create them in the n8n UI if missing."
