#!/usr/bin/env bash
# Checks the required .env keys on the VM, generates what can be generated, finds the Telegram chat id,
# and asks (hidden input) only for what is still missing. Never prints secret values.
# Usage: bash fix-env.sh [path-to-env-dir]   (default: ~/lead-radar)
set -uo pipefail
cd "${1:-$HOME/lead-radar}" || exit 1
[ -f .env ] || { echo "No .env in $(pwd)"; exit 1; }
cp .env ".env.bak.$(date +%Y%m%d-%H%M%S)" && chmod 600 .env

get() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- | sed 's/[[:space:]]#.*//;s/[[:space:]]*$//'; }

put() {
  K="$1" V="$2" python3 - <<'E'
import os, re
k, v = os.environ['K'], os.environ['V']
out, done = [], False
for line in open('.env').read().splitlines():
    if re.match(rf'^{re.escape(k)}=', line):
        if not done:
            out.append(f'{k}={v}'); done = True
    else:
        out.append(line)
if not done:
    out.append(f'{k}={v}')
open('.env', 'w').write('\n'.join(out) + '\n')
E
}

ask() { # $1=key $2=hint $3=1 hidden / 0 visible
  [ -n "$(get "$1")" ] && return
  local v
  echo "-> $1 is empty. $2"
  if [ "$3" = 1 ]; then read -rs -p "   Paste value (hidden): " v; echo; else read -r -p "   Paste value: " v; fi
  if [ -n "$v" ]; then put "$1" "$v"; else echo "   skipped"; fi
}

# 1. Generated automatically
for k in API_TOKEN N8N_ENCRYPTION_KEY; do
  if [ -z "$(get $k)" ]; then
    put $k "$(openssl rand -hex 32)"
    echo "generated $k (save N8N_ENCRYPTION_KEY in your password manager; restart the service that uses it)"
  fi
done

# 2. Typed by you
ask ANTHROPIC_API_KEY "Anthropic key (console.anthropic.com -> API keys)." 1
ask TELEGRAM_BOT_TOKEN "Bot token from BotFather." 1
ask AIRTABLE_TOKEN "Airtable PAT (airtable.com/create/tokens; scopes data.records r/w, schema.bases r/w)." 1
ask AIRTABLE_BASE_ID "Base ID from the base URL, starts with 'app'." 0
case "$(get AIRTABLE_BASE_ID)" in app*|"") ;; *) echo "WARNING: AIRTABLE_BASE_ID should start with 'app'";; esac

# 3. Telegram chat id: found automatically
if [ -z "$(get TELEGRAM_CHAT_ID)" ] && [ -n "$(get TELEGRAM_BOT_TOKEN)" ]; then
  for i in 1 2; do
    id=$(curl -s "https://api.telegram.org/bot$(get TELEGRAM_BOT_TOKEN)/getUpdates" | python3 -c "
import sys, json
try:
    r = [u['message']['chat']['id'] for u in json.load(sys.stdin)['result'] if 'message' in u]
    print(r[-1] if r else '')
except Exception:
    print('')")
    if [ -n "$id" ]; then put TELEGRAM_CHAT_ID "$id"; echo "TELEGRAM_CHAT_ID found automatically"; break; fi
    [ "$i" = 1 ] && read -r -p "Open @useleadradar_bot, press Start (or send /start), then press Enter here... " _
  done
  ask TELEGRAM_CHAT_ID "Auto-detect failed, paste the chat id." 0
fi

# 4. Summary (values are never printed)
echo; echo "=== .env status ==="
for k in API_TOKEN N8N_ENCRYPTION_KEY ANTHROPIC_API_KEY TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID AIRTABLE_TOKEN AIRTABLE_BASE_ID; do
  if [ -n "$(get $k)" ]; then echo "OK    $k"; else echo "EMPTY $k"; fi
done
echo
[ -f scripts/check_integrations.py ] && python3 scripts/check_integrations.py
