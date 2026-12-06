#!/usr/bin/env bash
# Runs the Lead Radar MCP server as the SELECT-only role `lead_radar_ro`. Extra args go to the server,
# e.g. `--transport http`. Claude Code does not load .env, so this reads only the three values it needs.
set -euo pipefail
cd "$(dirname "$0")/.."

env_value() {
  grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | sed -E 's/[[:space:]]+#.*$//'
}

password=$(env_value POSTGRES_RO_PASSWORD)
port=$(env_value POSTGRES_PORT)
db=$(env_value POSTGRES_DB)

export DATABASE_URL="postgresql://lead_radar_ro:${password}@127.0.0.1:${port:-5432}/${db:-lead_radar}"
export PROFILE_PATH="$PWD/profiles/robomate.yaml"
exec uv run --quiet --directory api python -m lead_radar.mcp "$@"
