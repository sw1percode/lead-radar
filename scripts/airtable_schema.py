"""Creates the Airtable `Leads` table if the base lacks it. Reads .env itself and prints no secrets.

n8n upserts into this table by `Org number`, so field names here must match the daily workflow.
"""

import json
import sys
import urllib.error
import urllib.request
from typing import Any

from check_integrations import ENV_FILE, TIMEOUT_S, parse_env

TABLE = "Leads"
SERVICES = ["Document processing", "CRM/ERP integration", "AI agent", "RPA"]
STATUSES = ["New", "Take", "Not ours"]


def _text(name: str) -> dict[str, Any]:
    return {"name": name, "type": "singleLineText"}


def _long(name: str) -> dict[str, Any]:
    return {"name": name, "type": "multilineText"}


def _int(name: str) -> dict[str, Any]:
    return {"name": name, "type": "number", "options": {"precision": 0}}


def _select(name: str, choices: list[str]) -> dict[str, Any]:
    return {"name": name, "type": "singleSelect", "options": {"choices": [{"name": c} for c in choices]}}


FIELDS = [
    _text("Company"),  # the first field is the primary one
    _text("Org number"),
    _text("City"),
    {"name": "Website", "type": "url"},
    _long("Contacts"),
    _text("Industry"),
    _long("Open roles"),
    _int("Signals count"),
    _int("Score"),
    _select("Service", SERVICES),
    {
        "name": "ROI USD/month",
        "type": "currency",
        "options": {"precision": 0, "symbol": "$"},
        "description": "Estimate of the automatable payroll, capped per company. Not a quote.",
    },
    _long("Reasons"),
    _long("Outreach draft"),
    _long("Ad links"),
    _select("Status", STATUSES),
    _int("Run id"),
]


def request(method: str, url: str, token: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as response:
        return json.load(response)


def main() -> int:
    env = parse_env(ENV_FILE.read_text())
    url = f"https://api.airtable.com/v0/meta/bases/{env['AIRTABLE_BASE_ID']}/tables"
    token = env["AIRTABLE_TOKEN"]
    try:
        tables = request("GET", url, token)["tables"]
        if any(t["name"] == TABLE for t in tables):
            print(f"{TABLE}: already exists")
            return 0
        request("POST", url, token, {"name": TABLE, "fields": FIELDS})
    except urllib.error.HTTPError as exc:
        print(f"{TABLE}: Airtable answered HTTP {exc.code}: {exc.read().decode()[:300]}", file=sys.stderr)
        return 1
    print(f"{TABLE}: created with {len(FIELDS)} fields")
    return 0


if __name__ == "__main__":
    sys.exit(main())
