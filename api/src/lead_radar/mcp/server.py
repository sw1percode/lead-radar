"""Read-only MCP server over the lead base. Tools answer in the docs/api.md shapes from lead_radar.queries."""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

import asyncpg
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, BeforeValidator, Field

from lead_radar import queries
from lead_radar.db import Connection
from lead_radar.domain import Country

# queries.LeadFilters has no text or service filter, so those run in Python over every lead that passes
# the SQL filters. The lead base is hundreds of companies, so one bounded scan is cheap.
SCAN_LIMIT = 5000

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)

INSTRUCTIONS = (
    "Lead Radar finds companies hiring for routine, automatable roles and scores them 0-100 as leads for "
    "an automation agency. Use search_leads to find leads, get_lead for reasons, postings and the outreach "
    "draft, and stats for the funnel and LLM cost. Contacts are public company addresses only. Outreach "
    "drafts are never sent automatically."
)


class LeadPage(BaseModel):
    items: list[queries.LeadSummary]
    total: int


@dataclass(frozen=True)
class LeadBase:
    connect: Callable[[], AbstractAsyncContextManager[Connection]]
    agency: str
    hot_threshold: int
    budget_usd: float


def read_only(pool: asyncpg.Pool) -> Callable[[], AbstractAsyncContextManager[Connection]]:
    """Every tool call runs in a read-only transaction, on top of the SELECT-only lead_radar_ro role."""

    @asynccontextmanager
    async def connect() -> AsyncIterator[Connection]:
        async with pool.acquire() as conn, conn.transaction(readonly=True):
            yield conn

    return connect


def matches(lead: queries.LeadSummary, query: str | None, service: str | None) -> bool:
    if service and (lead.service or "").casefold() != service.casefold():
        return False
    if not query:
        return True
    haystack = " ".join(filter(None, (lead.name, lead.domain, lead.city, lead.service))).casefold()
    return query.casefold() in haystack


def build_server(base: LeadBase) -> MCPServer:
    server = MCPServer("lead-radar", instructions=INSTRUCTIONS)

    @server.tool(annotations=READ_ONLY)
    async def search_leads(
        query: Annotated[
            str | None, Field(description="Text in the company name, domain, city or service")
        ] = None,
        country: Annotated[
            Country | None,
            BeforeValidator(lambda v: v.upper() if isinstance(v, str) else v),
            Field(description="ISO alpha-2 country code, e.g. SE"),
        ] = None,
        min_score: Annotated[int | None, Field(ge=0, le=100, description="Lowest score to include")] = None,
        service: Annotated[str | None, Field(description="Matching agency service, e.g. RPA")] = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
    ) -> LeadPage:
        """Find leads, best score first. `total` counts every match, `items` holds the first `limit`."""
        filters = queries.LeadFilters(min_score=min_score, country=country)
        async with base.connect() as conn:
            if not query and not service:
                items, total = await queries.list_leads(conn, filters, limit, 0)
                return LeadPage(items=items, total=total)
            leads, scanned = await queries.list_leads(conn, filters, SCAN_LIMIT, 0)
        if scanned > SCAN_LIMIT:
            raise ToolError(f"{scanned} leads match the SQL filters; narrow them with country or min_score")
        found = [lead for lead in leads if matches(lead, query, service)]
        return LeadPage(items=found[:limit], total=len(found))

    @server.tool(annotations=READ_ONLY)
    async def get_lead(
        id: Annotated[int, Field(description="company_id from search_leads")],
    ) -> queries.LeadDetail:
        """One lead with score reasons, enrichment facts, job postings, feedback and the outreach draft."""
        async with base.connect() as conn:
            lead = await queries.get_lead(conn, id)
        if lead is None:
            raise ToolError(f"No lead with id {id}")
        return lead

    @server.tool(annotations=READ_ONLY)
    async def stats() -> queries.Stats:
        """Funnel counts, signals by source and country, LLM cost this month and the latest runs."""
        async with base.connect() as conn:
            return await queries.stats(conn, base.agency, base.hot_threshold, base.budget_usd)

    return server
