#!/usr/bin/env bash
# Deploy to the Oracle VM: build the dashboard here, sync the repo, then build and start the prod stack there.
# Safe to re-run. The server's .env is copied by hand once (docs/deploy.md) and is never synced or overwritten.
# DEPLOY_HOST and DEPLOY_USER come from the environment or the local .env.
set -euo pipefail
cd "$(dirname "$0")/.."

REMOTE_DIR=lead-radar # relative to the remote user's home

# Reads one key without sourcing .env: some values, such as HTTP_USER_AGENT, are not valid shell.
env_value() {
  [[ -f .env ]] || return 0
  sed -n "s/^$1=\([^[:space:]#]*\).*/\1/p" .env | tail -n 1
}

DEPLOY_HOST=${DEPLOY_HOST:-$(env_value DEPLOY_HOST)}
DEPLOY_USER=${DEPLOY_USER:-$(env_value DEPLOY_USER)}
DOMAIN=${DOMAIN:-$(env_value DOMAIN)}
if [[ -z $DEPLOY_HOST || -z $DEPLOY_USER || -z $DOMAIN ]]; then
  echo "Set DEPLOY_HOST, DEPLOY_USER and DOMAIN in .env or the environment." >&2
  exit 1
fi
target="$DEPLOY_USER@$DEPLOY_HOST"

echo "==> Building the dashboard"
(cd dashboard && pnpm install --frozen-lockfile && pnpm build)

echo "==> Syncing to $target:~/$REMOTE_DIR"
# Excluded paths are also kept on the server despite --delete, so its .env survives every sync.
rsync -az --delete \
  --exclude .git \
  --exclude .env \
  --exclude '.env.*' \
  --exclude node_modules/ \
  --exclude .venv/ \
  --exclude .claude/ \
  --exclude CLAUDE.local.md \
  --exclude .omc/ \
  --exclude .playwright-cli/ \
  --exclude artifacts/ \
  --exclude /data/ \
  --exclude n8n/data/ \
  --exclude n8n/.export/ \
  --exclude __pycache__/ \
  --exclude .pytest_cache/ \
  --exclude .ruff_cache/ \
  --exclude .mypy_cache/ \
  --exclude .DS_Store \
  ./ "$target:$REMOTE_DIR/"

echo "==> Building and starting the stack"
# shellcheck disable=SC2029 # REMOTE_DIR is meant to expand here; the quoted heredoc expands only remotely
ssh "$target" "cd $REMOTE_DIR && bash -s" <<'REMOTE'
set -euo pipefail
compose=(docker compose -f docker-compose.prod.yml)

if [[ ! -f .env ]]; then
  echo "~/lead-radar/.env is missing: copy it to the server first (docs/deploy.md)." >&2
  exit 1
fi
# Compose reads `KEY=   # note` as the value "# note", so an empty key would silently get its comment.
commented=$(grep -oE '^[A-Za-z_][A-Za-z0-9_]*=[[:space:]]+#' .env | cut -d= -f1 || true)
if [[ -n $commented ]]; then
  echo "Empty keys with an inline comment in .env (delete the comment or set a value):" $commented >&2
  exit 1
fi

"${compose[@]}" config -q
"${compose[@]}" build --pull
# Migrations run inside `up`: the api waits for the one-shot migrate service to exit 0.
"${compose[@]}" up -d --wait --remove-orphans

"${compose[@]}" exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read().decode())"
"${compose[@]}" ps
REMOTE

echo "==> Checking https://$DOMAIN through the tunnel"
curl -fsS --max-time 15 "https://$DOMAIN/healthz"
echo "==> Deployed"
