"""Checks the integration credentials in .env with one cheap request each. Prints statuses, never secrets."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
TIMEOUT_S = 10


def parse_env(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep or key.startswith("#"):
            continue
        values[key.strip()] = value.split(" #", 1)[0].strip()
    return values


def get_json(url: str, headers: dict[str, str]) -> Any:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        return json.load(response)


def check_anthropic(env: dict[str, str]) -> str:
    model = env["ANTHROPIC_MODEL"]
    get_json(
        f"https://api.anthropic.com/v1/models/{model}",
        {"x-api-key": env["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
    )
    return f"ok, {model} is available"


def check_airtable(env: dict[str, str]) -> str:
    body = get_json(
        f"https://api.airtable.com/v0/meta/bases/{env['AIRTABLE_BASE_ID']}/tables",
        {"Authorization": f"Bearer {env['AIRTABLE_TOKEN']}"},
    )
    return f"ok, base has {len(body['tables'])} table(s)"


def check_telegram(env: dict[str, str]) -> str:
    body = get_json(f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/getUpdates", {})
    # Each update carries one payload (message, channel_post, my_chat_member, ...); most have a chat.
    chats = {
        (payload["chat"]["id"], payload["chat"]["type"])
        for update in body["result"]
        for payload in update.values()
        if isinstance(payload, dict) and "chat" in payload
    }
    if not chats:
        # Telegram keeps undelivered updates for 24 hours only.
        return "token ok, but no recent messages: write to the bot and run again"
    return "ok, chats: " + ", ".join(f"{chat_id} ({kind})" for chat_id, kind in sorted(chats))


CHECKS = {"anthropic": check_anthropic, "airtable": check_airtable, "telegram": check_telegram}


def describe_error(exc: Exception) -> str:
    # urllib error messages can contain the request URL, and the Telegram token is part of it.
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, KeyError):
        return f"missing {exc.args[0]} in .env"
    return type(exc).__name__


def main() -> int:
    env = parse_env(ENV_FILE.read_text())
    failed = False
    for name, check in CHECKS.items():
        try:
            print(f"{name}: {check(env)}")
        except (urllib.error.URLError, KeyError, TimeoutError, ValueError) as exc:
            print(f"{name}: FAILED, {describe_error(exc)}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
