#!/usr/bin/env bash
# macOS notification for Notification/Stop events. Wired per developer in .claude/settings.local.json.
command -v osascript >/dev/null || exit 0

message=$(jq -r '.message // "Finished"')
osascript - "$message" >/dev/null 2>&1 <<'APPLESCRIPT' || true
on run argv
  display notification (item 1 of argv) with title "Claude Code · lead-radar"
end run
APPLESCRIPT
