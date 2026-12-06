#!/usr/bin/env python3
"""Strip instance-specific and sensitive data from n8n workflow exports.

Credential ids, pinData (may hold real records), meta.instanceId and public webhook
hosts are removed; credential names stay so n8n relinks them on import. Values of a node named
`Config` (instance settings such as a Telegram chat id) are reset to a placeholder.
Stdlib only: runs from pre-commit, CI and Claude Code hooks without a venv.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

VOLATILE_TOP_LEVEL_KEYS = (
    "pinData",
    "versionId",
    "activeVersionId",
    "createdAt",
    "updatedAt",
    "triggerCount",
    "shared",
    "homeProject",
    "isArchived",
)
WEBHOOK_URL_RE = re.compile(r"https?://(?!localhost\b|127\.0\.0\.1\b)[^/\s\"']+/(webhook(?:-test)?)/")
WEBHOOK_PLACEHOLDER = r"https://example.invalid/\1/"
CONFIG_NODE = "Config"
CONFIG_PLACEHOLDER = "SET_ME"


class SanitizeError(Exception):
    pass


def sanitize_workflow(workflow: dict[str, Any]) -> dict[str, Any]:
    if "nodes" not in workflow:
        raise SanitizeError("not an n8n workflow: missing 'nodes'")

    clean = {k: v for k, v in workflow.items() if k not in VOLATILE_TOP_LEVEL_KEYS}

    meta = clean.get("meta")
    if isinstance(meta, dict):
        clean["meta"] = {k: v for k, v in meta.items() if k != "instanceId"}

    clean["nodes"] = [_replace_webhook_urls(_sanitize_node(node)) for node in clean["nodes"]]
    return clean


def _sanitize_node(node: dict[str, Any]) -> dict[str, Any]:
    if node.get("name") == CONFIG_NODE:
        node = _reset_config(node)
    credentials = node.get("credentials")
    if not isinstance(credentials, dict):
        return node
    stripped = {
        cred_type: {k: v for k, v in cred.items() if k != "id"} if isinstance(cred, dict) else cred
        for cred_type, cred in credentials.items()
    }
    return {**node, "credentials": stripped}


def _reset_config(node: dict[str, Any]) -> dict[str, Any]:
    parameters = node.get("parameters", {})
    assignments = parameters.get("assignments", {}).get("assignments", [])
    if not assignments:
        return node
    reset = [{**a, "value": CONFIG_PLACEHOLDER} for a in assignments if isinstance(a, dict)]
    return {
        **node,
        "parameters": {**parameters, "assignments": {**parameters["assignments"], "assignments": reset}},
    }


def _replace_webhook_urls(value: Any) -> Any:
    if isinstance(value, str):
        return WEBHOOK_URL_RE.sub(WEBHOOK_PLACEHOLDER, value)
    if isinstance(value, list):
        return [_replace_webhook_urls(v) for v in value]
    if isinstance(value, dict):
        return {k: _replace_webhook_urls(v) for k, v in value.items()}
    return value


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "workflow"


def dump(workflow: dict[str, Any]) -> str:
    return json.dumps(workflow, indent=2, ensure_ascii=False) + "\n"


def load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SanitizeError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SanitizeError("top-level JSON must be an object")
    return data


def is_clean(path: Path) -> bool:
    return dump(sanitize_workflow(load(path))) == path.read_text(encoding="utf-8")


def write_sanitized(path: Path, out_dir: Path | None) -> None:
    workflow = load(path)
    target = out_dir / f"{slugify(str(workflow.get('name', path.stem)))}.json" if out_dir else path
    target.write_text(dump(sanitize_workflow(workflow)), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sanitize n8n workflow exports.")
    parser.add_argument("files", nargs="+", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if any file needs sanitizing")
    mode.add_argument("--out-dir", type=Path, help="write sanitized copies here")
    args = parser.parse_args(argv)

    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)

    failed = False
    for path in args.files:
        try:
            if args.check and not is_clean(path):
                print(f"{path}: not sanitized, run scripts/n8n_sanitize.py on it", file=sys.stderr)
                failed = True
            elif not args.check:
                write_sanitized(path, args.out_dir)
        except SanitizeError as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
