import re
from collections.abc import Sequence

from lead_radar.profile import ExclusionRule


def exclusion_reason(org_number: str, names: Sequence[str], rules: Sequence[ExclusionRule]) -> str | None:
    """Why the company is not a client, or None. The reason is stored with the company."""
    # Swedish org numbers starting with 2 belong to the state, regions and municipalities.
    if org_number.startswith("2"):
        return "Public sector: org number"
    lowered = [name.lower() for name in names]
    for rule in rules:
        for pattern in rule.name_patterns:
            if any(_matches(pattern.lower(), name) for name in lowered):
                return f"{rule.reason}: {pattern}"
    return None


def _matches(pattern: str, name: str) -> bool:
    # Short patterns ("oio", "sitel") must start a word, or they hit unrelated names such as "Radio AB".
    if len(pattern) <= 5:
        return re.search(rf"(?<!\w){re.escape(pattern)}", name) is not None
    return pattern in name
