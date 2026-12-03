#!/usr/bin/env bash
# PreToolUse guard for what permission rules can't express reliably:
# env files referenced from Bash, secret-looking file names, raw data, and destructive
# command variants (rm -fr, push -f after the branch, curl | sh).
set -euo pipefail

input=$(cat)
tool=$(jq -r '.tool_name' <<<"$input")

deny() {
  echo "Blocked by .claude/hooks/guard.sh: $1" >&2
  exit 2
}

check_path() {
  local rel=${1#"$CLAUDE_PROJECT_DIR"/}
  local name
  name=$(basename "$rel" | tr '[:upper:]' '[:lower:]')

  [[ $name == .env.example ]] && return 0
  [[ $name == .env || $name == .env.* ]] && deny "$rel is an env file; change .env.example instead"
  [[ $name =~ (^|[._-])(secrets?|keys?)([._-]|$) || $name == *.pem ]] && deny "$rel looks like a secret or key file"
  [[ $rel == data/raw/* ]] && deny "$rel is raw source data; only connectors write there"
  return 0
}

check_command() {
  local cmd=$1
  local env_ref='(^|[^[:alnum:]_])\.env([^[:alnum:]_-]|$)'
  local rm_rf='(^|[;&|(`[:space:]])rm[[:space:]]+(-[[:alpha:]]*[rR][[:alpha:]]*f|-[[:alpha:]]*f[[:alpha:]]*[rR]|-[rR][[:space:]]+-f|-f[[:space:]]+-[rR]|.*--recursive)'
  local force_push='git[[:space:]]+push([[:space:]].*)?[[:space:]](-f|--force[[:alnum:]-]*)([[:space:]]|$)'
  local pipe_to_shell='(curl|wget)[^|]*\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da)?sh([[:space:]]|$)'

  [[ ${cmd//.env.example/} =~ $env_ref ]] && deny "the command references an env file"
  [[ $cmd =~ $rm_rf ]] && deny "recursive rm; delete specific paths or ask the user"
  [[ $cmd =~ $force_push ]] && deny "force push is not allowed"
  [[ $cmd =~ $pipe_to_shell ]] && deny "piping a download into a shell is not allowed"
  return 0
}

case $tool in
  Bash) check_command "$(jq -r '.tool_input.command // empty' <<<"$input")" ;;
  Edit | Write) check_path "$(jq -r '.tool_input.file_path // empty' <<<"$input")" ;;
  NotebookEdit) check_path "$(jq -r '.tool_input.notebook_path // empty' <<<"$input")" ;;
esac
exit 0
