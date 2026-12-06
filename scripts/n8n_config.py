"""Fill the `Config` node of n8n workflows from .env before import; export resets them (n8n_sanitize).

A Config field `telegram_chat_id` takes the value of `TELEGRAM_CHAT_ID`. Prints field names, never values.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from check_integrations import ENV_FILE, parse_env

from n8n_sanitize import CONFIG_NODE, dump


def fill_config(workflow: dict[str, Any], env: dict[str, str]) -> list[str]:
    """Set Config values in place and return the names of fields .env left empty."""
    missing = []
    for node in workflow.get("nodes", []):
        if node.get("name") != CONFIG_NODE:
            continue
        for assignment in node["parameters"]["assignments"]["assignments"]:
            value = env.get(assignment["name"].upper(), "")
            assignment["value"] = value
            if not value:
                missing.append(assignment["name"])
    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    env = parse_env(ENV_FILE.read_text())
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in args.files:
        workflow = json.loads(path.read_text(encoding="utf-8"))
        for name in fill_config(workflow, env):
            print(f"{path.name}: {name.upper()} is empty in .env", file=sys.stderr)
        (args.out_dir / path.name).write_text(dump(workflow), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
