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
  sed -n "s/^$1=[\"']\{0,1\}\([^\"'[:space:]#]*\).*/\1/p" .env | tail -n 1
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
# .gitignore decides what stays local (.env, node_modules, .venv, private notes); the built dashboard is the
# one ignored path that must ship. Excluded paths also survive --delete, so the server's .env is never removed.
rsync -az --delete \
  --include=/dashboard/dist/ --include='/dashboard/dist/***' \
  --exclude=/.git --exclude=/.claude/ \
  --filter=':- .gitignore' \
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
# The placeholders are public in .env.example; API_TOKEN guards the public /api writes.
placeholders=$(grep -oE '^[A-Za-z_][A-Za-z0-9_]*=change-me' .env | cut -d= -f1 || true)
if [[ -n $placeholders ]]; then
  echo "Keys still set to a .env.example placeholder:" $placeholders >&2
  exit 1
fi

"${compose[@]}" config -q
"${compose[@]}" build --pull
# Migrations run inside `up`: the api waits for the one-shot migrate service to exit 0.
# The timeout turns a service stuck in a restart loop (bad token or key) into a failed deploy.
"${compose[@]}" up -d --wait --wait-timeout 300 --remove-orphans

"${compose[@]}" exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read().decode())"
"${compose[@]}" ps
REMOTE

echo "==> Checking https://$DOMAIN through the tunnel"
curl -fsS --max-time 15 "https://$DOMAIN/healthz"
echo "==> Deployed"
