from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from mcp import Client

from lead_radar import queries
from lead_radar.db import Connection
from lead_radar.domain import Source
from lead_radar.mcp.server import SCAN_LIMIT, LeadBase, build_server, read_only

NOW = datetime(2026, 12, 6, 6, 3, 40, tzinfo=UTC)
CONN: Any = object()


def lead(
    company_id: int, name: str, score: int | None, service: str | None, city: str
) -> queries.LeadSummary:
    return queries.LeadSummary(
        company_id=company_id,
        name=name,
        country="SE",
        org_number=None,
        city=city,
        domain=f"{name.split()[0].lower()}.example",
        score=score,
        service=service,
        roi_monthly_usd=None if score is None else 1000.0,
        signal_count=2,
        routine_signal_count=1,
        sources=[Source.JOBTECH],
        latest_signal_at=NOW,
        scored_at=None if score is None else NOW,
        verdict=None,
        changed_at=NOW,
    )


LEADS = [
    lead(42, "Nordfrakt AB", 84, "Document processing", "Göteborg"),
    lead(57, "Vasa Bygghandel AB", 78, "RPA", "Västerås"),
    lead(63, "Kronlund Redovisning AB", 76, "Document processing", "Stockholm"),
    lead(117, "Hamnstad Logistik AB", None, None, "Helsingborg"),
]


@asynccontextmanager
async def fake_connect() -> AsyncIterator[Connection]:
    yield CONN


@pytest.fixture
def client() -> Client:
    base = LeadBase(connect=fake_connect, agency="Robomate", hot_threshold=70, budget_usd=10.0)
    return Client(build_server(base))


@pytest.fixture
def list_leads(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock(return_value=(LEADS, len(LEADS)))
    monkeypatch.setattr(queries, "list_leads", mock)
    return mock


async def test_tools_are_read_only(client: Client) -> None:
    async with client:
        tools = (await client.list_tools()).tools

    assert {tool.name for tool in tools} == {"search_leads", "get_lead", "stats"}
    assert all(tool.annotations and tool.annotations.read_only_hint for tool in tools)


async def test_search_passes_sql_filters(client: Client, list_leads: AsyncMock) -> None:
    async with client:
        await client.call_tool("search_leads", {"country": "SE", "min_score": 70})

    conn, filters, limit, offset = list_leads.call_args.args
    assert conn is CONN
    assert filters == queries.LeadFilters(min_score=70, country="SE")
    assert (limit, offset) == (SCAN_LIMIT, 0)


async def test_search_filters_text_and_service_case_insensitively(
    client: Client, list_leads: AsyncMock
) -> None:
    async with client:
        by_city = await client.call_tool("search_leads", {"query": "göteborg"})
        by_service = await client.call_tool("search_leads", {"service": "document PROCESSING", "limit": 1})

    assert by_city.structured_content is not None
    assert [item["company_id"] for item in by_city.structured_content["items"]] == [42]
    assert by_service.structured_content == {
        "items": [LEADS[0].model_dump(mode="json")],
        "total": 2,
    }


async def test_search_rejects_invalid_arguments(client: Client, list_leads: AsyncMock) -> None:
    async with client:
        result = await client.call_tool("search_leads", {"country": "sweden", "limit": 500})

    assert result.is_error
    list_leads.assert_not_awaited()


async def test_get_lead_returns_detail(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    detail = queries.LeadDetail(
        **LEADS[0].model_dump(),
        reasons=["3 open order-processing roles"],
        outreach_draft="Hi Nordfrakt team, ...",
        model="claude-sonnet-5-5",
        enrichment=None,
        signals=[],
        feedback=[],
    )
    get_lead = AsyncMock(return_value=detail)
    monkeypatch.setattr(queries, "get_lead", get_lead)

    async with client:
        result = await client.call_tool("get_lead", {"id": 42})

    get_lead.assert_awaited_once_with(CONN, 42)
    assert result.structured_content == detail.model_dump(mode="json")


async def test_get_lead_unknown_id_is_a_tool_error(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(queries, "get_lead", AsyncMock(return_value=None))

    async with client:
        result = await client.call_tool("get_lead", {"id": 999})

    assert result.is_error
    assert "No lead with id 999" in str(result.content)


async def test_stats_uses_profile_and_budget(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    stats = AsyncMock(side_effect=RuntimeError("stop"))
    monkeypatch.setattr(queries, "stats", stats)

    async with client:
        await client.call_tool("stats", {})

    stats.assert_awaited_once_with(CONN, "Robomate", 70, 10.0)


async def test_read_only_opens_a_read_only_transaction() -> None:
    conn = MagicMock()
    pool = MagicMock()
    pool.acquire.return_value.__aenter__.return_value = conn

    async with read_only(pool)() as acquired:
        assert acquired is conn

    conn.transaction.assert_called_once_with(readonly=True)
