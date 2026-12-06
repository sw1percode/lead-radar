from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from mcp import Client

from lead_radar import queries
from lead_radar.db import Connection
from lead_radar.domain import RunKind, Source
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


async def test_search_without_text_pages_in_sql(client: Client, list_leads: AsyncMock) -> None:
    list_leads.return_value = (LEADS[:2], 37)

    async with client:
        result = await client.call_tool("search_leads", {"country": "se", "min_score": 70, "limit": 2})

    list_leads.assert_awaited_once_with(CONN, queries.LeadFilters(min_score=70, country="SE"), 2, 0)
    assert result.structured_content is not None
    assert result.structured_content["total"] == 37


async def test_search_with_text_scans_up_to_the_limit(client: Client, list_leads: AsyncMock) -> None:
    async with client:
        await client.call_tool("search_leads", {"query": "ab"})
        list_leads.return_value = (LEADS, SCAN_LIMIT + 1)
        too_many = await client.call_tool("search_leads", {"query": "ab"})

    assert list_leads.call_args.args[2:] == (SCAN_LIMIT, 0)
    assert too_many.is_error
    assert "narrow them" in str(too_many.content)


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
    result_stats = queries.Stats(
        agency="Robomate",
        hot_threshold=70,
        funnel=queries.Funnel(
            signals=340, routine_signals=128, companies=61, enriched=40, scored=40, hot=12, taken=3
        ),
        signals_by_source=[queries.SourceCount(source=Source.JOBTECH, count=340)],
        signals_by_country=[queries.CountryCount(country="SE", count=340)],
        llm_cost=queries.LlmCost(month_usd=1.84, budget_usd=10.0, by_purpose=[], by_day=[]),
        last_runs={RunKind.COLLECT: None, RunKind.PROCESS: None},
    )
    stats = AsyncMock(return_value=result_stats)
    monkeypatch.setattr(queries, "stats", stats)

    async with client:
        result = await client.call_tool("stats", {})

    stats.assert_awaited_once_with(CONN, "Robomate", 70, 10.0)
    assert result.structured_content == result_stats.model_dump(mode="json")


async def test_read_only_opens_a_read_only_transaction() -> None:
    conn = MagicMock()
    pool = MagicMock()
    pool.acquire.return_value.__aenter__.return_value = conn

    async with read_only(pool)() as acquired:
        assert acquired is conn

    conn.transaction.assert_called_once_with(readonly=True)
