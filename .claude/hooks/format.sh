#!/usr/bin/env bash
# PostToolUse: format the edited file. Lint errors that can't be auto-fixed go back to Claude (exit 2).
set -euo pipefail

file=$(jq -r '.tool_input.file_path // empty')
[[ -n $file && -f $file ]] || exit 0
cd "$CLAUDE_PROJECT_DIR"
rel=${file#"$CLAUDE_PROJECT_DIR"/}

fail() {
  echo "$1" >&2
  exit 2
}

# Prefer the ruff version pinned in api/uv.lock once the API project exists.
ruff() {
  if [[ -f api/pyproject.toml ]]; then
    uv run --quiet --project api ruff "$@"
  else
    uvx --quiet ruff "$@"
  fi
}

case $rel in
  n8n/workflows/*.json)
    out=$(python3 scripts/n8n_sanitize.py "$rel" 2>&1) || fail "$out"
    ;;
  *.py)
    ruff format --quiet "$rel"
    out=$(ruff check --fix --quiet "$rel" 2>&1) || fail "$out"
    ;;
  dashboard/*.ts | dashboard/*.tsx | dashboard/*.css | dashboard/*.json)
    [[ -d dashboard/node_modules ]] || exit 0
    cd dashboard
    pnpm exec prettier --write --log-level warn "${rel#dashboard/}"
    if [[ $rel == *.ts || $rel == *.tsx ]]; then
      out=$(pnpm exec oxlint --fix "${rel#dashboard/}" 2>&1) || fail "$out"
    fi
    ;;
esac
exit 0
