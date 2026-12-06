import json
from pathlib import Path
from typing import Any

import pytest

from lead_radar.sources.jobtech import parse_hit

FIXTURE = Path(__file__).parent / "fixtures" / "jobtech" / "search_routine_roles.json"


@pytest.fixture
def hits() -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = json.loads(FIXTURE.read_text())["hits"]
    return hits


def test_parse_hit_keeps_whitelisted_fields(hits: list[dict[str, Any]]) -> None:
    posting = parse_hit(hits[1])

    assert posting is not None
    assert posting.external_id == "31817945"
    assert posting.org_number == "5566747449"
    assert posting.company_url == "https://www.studentconsulting.com"
    assert posting.role_id == "bjqk_F3A_5Hk"
    assert posting.location == "Borlänge"
    assert posting.country == "SE"
    assert posting.posted_at is not None
    assert posting.posted_at.utcoffset() is not None


def test_parse_hit_never_carries_contacts(hits: list[dict[str, Any]]) -> None:
    dumped = " ".join(p.model_dump_json() for hit in hits if (p := parse_hit(hit)) is not None)

    assert "Test Person" not in dumped
    assert "contact@example.com" not in dumped
    assert "+46000000000" not in dumped


def test_parse_hit_skips_ads_without_org_number(hits: list[dict[str, Any]]) -> None:
    hit = {**hits[0], "employer": {**hits[0]["employer"], "organization_number": None}}

    assert parse_hit(hit) is None
