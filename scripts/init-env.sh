#!/usr/bin/env bash
# Create .env from .env.example and fill local-only secrets with random values.
# API keys (Anthropic, Airtable, ...) stay empty: the user fills them by hand.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -f .env ]]; then
  echo ".env already exists; not touching it." >&2
  exit 1
fi

rand() { openssl rand -hex "$1"; }

sed \
  -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(rand 16)|" \
  -e "s|^POSTGRES_APP_PASSWORD=.*|POSTGRES_APP_PASSWORD=$(rand 16)|" \
  -e "s|^POSTGRES_RO_PASSWORD=.*|POSTGRES_RO_PASSWORD=$(rand 16)|" \
  -e "s|^N8N_DB_PASSWORD=.*|N8N_DB_PASSWORD=$(rand 16)|" \
  -e "s|^API_TOKEN=.*|API_TOKEN=$(rand 24)|" \
  -e "s|^N8N_ENCRYPTION_KEY=.*|N8N_ENCRYPTION_KEY=$(rand 32)|" \
  .env.example > .env
chmod 600 .env
echo "Created .env with random local secrets. Fill in API keys by hand."
