#!/usr/bin/env bash
# Launches postgres-mcp for Claude Code as the SELECT-only role, in restricted mode.
# Claude Code does not load .env, so this reads only the three values it needs from it.
set -euo pipefail
cd "$(dirname "$0")/.."

env_value() {
  grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | sed -E 's/[[:space:]]+#.*$//'
}

password=$(env_value POSTGRES_RO_PASSWORD)
port=$(env_value POSTGRES_PORT)
db=$(env_value POSTGRES_DB)

export DATABASE_URI="postgresql://lead_radar_ro:${password}@127.0.0.1:${port:-5432}/${db:-lead_radar}"
exec uvx --quiet postgres-mcp@0.3.0 --access-mode=restricted
