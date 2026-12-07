"""Read models of docs/api.md. The REST API and the MCP server both answer from these queries."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, JsonValue

from lead_radar.db import Connection
from lead_radar.domain import Country, FeedbackChannel, LlmPurpose, Run, RunKind, Source, Verdict


class LeadSummary(BaseModel):
    company_id: int
    name: str
    country: Country
    org_number: str | None
    city: str | None
    domain: str | None
    score: int | None
    service: str | None
    # Our estimate of the automatable payroll, capped per company (ADR 0008); not a quote.
    roi_monthly_usd: float | None
    signal_count: int
    routine_signal_count: int
    sources: list[Source]
    latest_signal_at: datetime | None
    scored_at: datetime | None
    verdict: Verdict | None
    changed_at: datetime


class Enrichment(BaseModel):
    website: str
    facts: dict[str, JsonValue]
    fetched_at: datetime


class LeadSignal(BaseModel):
    id: int
    source: Source
    title: str
    url: str
    location: str | None
    posted_at: datetime | None
    is_routine: bool | None


class LeadFeedback(BaseModel):
    verdict: Verdict
    channel: FeedbackChannel
    created_at: datetime


class LeadDetail(LeadSummary):
    reasons: list[str]
    outreach_draft: str | None
    model: str | None
    enrichment: Enrichment | None
    signals: list[LeadSignal]
    feedback: list[LeadFeedback]


class LeadFilters(BaseModel):
    min_score: int | None = None
    country: str | None = None
    source: Source | None = None
    verdict: Verdict | None = None
    no_verdict: bool = False
    scored_since: datetime | None = None
    changed_since: datetime | None = None


_LEADS = """
WITH latest_score AS (
    SELECT DISTINCT ON (company_id) * FROM scores ORDER BY company_id, created_at DESC, id DESC
), latest_feedback AS (
    SELECT DISTINCT ON (company_id) * FROM feedback ORDER BY company_id, created_at DESC, id DESC
), sig AS (
    SELECT company_id,
           count(*) AS signal_count,
           count(*) FILTER (WHERE is_routine) AS routine_signal_count,
           array_agg(DISTINCT source ORDER BY source) AS sources,
           max(coalesce(posted_at, collected_at)) AS latest_signal_at
    FROM signals WHERE company_id IS NOT NULL GROUP BY company_id
), lead AS (
    SELECT c.id AS company_id, c.name, c.country, c.org_number, c.city, c.domain,
           ls.score, ls.service, ls.roi_monthly_usd::float8 AS roi_monthly_usd,
           sig.signal_count, sig.routine_signal_count, sig.sources, sig.latest_signal_at,
           ls.created_at AS scored_at, lf.verdict,
           greatest(c.updated_at, ls.created_at, lf.created_at) AS changed_at,
           ls.reasons, ls.outreach_draft, ls.model
    FROM companies c
    JOIN sig ON sig.company_id = c.id
    LEFT JOIN latest_score ls ON ls.company_id = c.id
    LEFT JOIN latest_feedback lf ON lf.company_id = c.id
    WHERE sig.routine_signal_count > 0 AND c.excluded_reason IS NULL
)
"""

_FILTER = """
WHERE ($1::int IS NULL OR score >= $1)
  AND ($2::text IS NULL OR country = $2)
  AND ($3::text IS NULL OR $3 = ANY (sources))
  AND ($4::text IS NULL OR verdict = $4)
  AND (NOT $5 OR verdict IS NULL)
  AND ($6::timestamptz IS NULL OR scored_at >= $6)
  AND ($7::timestamptz IS NULL OR changed_at >= $7)
"""

_SUMMARY_FIELDS = ", ".join(LeadSummary.model_fields)


async def list_leads(
    conn: Connection, filters: LeadFilters, limit: int, offset: int
) -> tuple[list[LeadSummary], int]:
    args = (
        filters.min_score,
        filters.country,
        filters.source,
        filters.verdict,
        filters.no_verdict,
        filters.scored_since,
        filters.changed_since,
    )
    rows = await conn.fetch(
        f"{_LEADS} SELECT {_SUMMARY_FIELDS} FROM lead {_FILTER} "
        "ORDER BY score DESC NULLS LAST, latest_signal_at DESC NULLS LAST, company_id LIMIT $8 OFFSET $9",
        *args,
        limit,
        offset,
    )
    total: int = await conn.fetchval(f"{_LEADS} SELECT count(*) FROM lead {_FILTER}", *args)
    return [LeadSummary(**row) for row in rows], total


async def get_lead(conn: Connection, company_id: int) -> LeadDetail | None:
    row = await conn.fetchrow(f"{_LEADS} SELECT * FROM lead WHERE company_id = $1", company_id)
    if row is None:
        return None
    enrichment = await conn.fetchrow(
        "SELECT website, facts, fetched_at FROM enrichments WHERE company_id = $1", company_id
    )
    signals = await conn.fetch(
        "SELECT id, source, title, url, location, posted_at, is_routine FROM signals WHERE company_id = $1 "
        "ORDER BY coalesce(posted_at, collected_at) DESC, id DESC",
        company_id,
    )
    feedback = await conn.fetch(
        "SELECT verdict, channel, created_at FROM feedback WHERE company_id = $1 "
        "ORDER BY created_at DESC, id DESC",
        company_id,
    )
    return LeadDetail(
        **{**row, "reasons": row["reasons"] or []},
        enrichment=Enrichment(**enrichment) if enrichment else None,
        signals=[LeadSignal(**s) for s in signals],
        feedback=[LeadFeedback(**f) for f in feedback],
    )


class Funnel(BaseModel):
    signals: int
    routine_signals: int
    companies: int
    enriched: int
    scored: int
    hot: int
    taken: int


class SourceCount(BaseModel):
    source: Source
    count: int


class CountryCount(BaseModel):
    country: Country
    count: int


class PurposeCost(BaseModel):
    purpose: LlmPurpose
    calls: int
    cost_usd: float


class DayCost(BaseModel):
    date: date
    cost_usd: float


class LlmCost(BaseModel):
    month_usd: float
    budget_usd: float
    by_purpose: list[PurposeCost]
    by_day: list[DayCost]


class Stats(BaseModel):
    agency: str
    hot_threshold: int
    funnel: Funnel
    signals_by_source: list[SourceCount]
    signals_by_country: list[CountryCount]
    llm_cost: LlmCost
    last_runs: dict[RunKind, Run | None]


_FUNNEL = f"""
{_LEADS}
SELECT (SELECT count(*) FROM signals) AS signals,
       (SELECT count(*) FROM signals WHERE is_routine) AS routine_signals,
       (SELECT count(*) FROM lead) AS companies,
       (SELECT count(*) FROM enrichments) AS enriched,
       (SELECT count(*) FROM lead WHERE score IS NOT NULL) AS scored,
       (SELECT count(*) FROM lead WHERE score >= $1) AS hot,
       (SELECT count(*) FROM lead WHERE verdict = 'take') AS taken
"""

_MONTH = "created_at >= date_trunc('month', now())"


async def stats(conn: Connection, agency: str, hot_threshold: int, budget_usd: float) -> Stats:
    funnel: Any = await conn.fetchrow(_FUNNEL, hot_threshold)
    by_source = await conn.fetch(
        "SELECT source, count(*) AS count FROM signals GROUP BY source ORDER BY count DESC, source"
    )
    by_country = await conn.fetch(
        "SELECT country, count(*) AS count FROM signals GROUP BY country ORDER BY count DESC, country"
    )
    by_purpose = await conn.fetch(
        f"SELECT purpose, count(*) AS calls, sum(cost_usd)::float8 AS cost_usd FROM llm_calls WHERE {_MONTH} "
        "GROUP BY purpose ORDER BY purpose"
    )
    by_day = await conn.fetch(
        f"SELECT created_at::date AS date, sum(cost_usd)::float8 AS cost_usd FROM llm_calls WHERE {_MONTH} "
        "GROUP BY 1 ORDER BY 1"
    )
    last_runs = {
        kind: await conn.fetchrow(
            "SELECT * FROM runs WHERE kind = $1 ORDER BY started_at DESC, id DESC LIMIT 1", kind
        )
        for kind in RunKind
    }
    return Stats(
        agency=agency,
        hot_threshold=hot_threshold,
        funnel=Funnel(**funnel),
        signals_by_source=[SourceCount(**r) for r in by_source],
        signals_by_country=[CountryCount(**r) for r in by_country],
        llm_cost=LlmCost(
            month_usd=sum(r["cost_usd"] for r in by_purpose),
            budget_usd=budget_usd,
            by_purpose=[PurposeCost(**r) for r in by_purpose],
            by_day=[DayCost(**r) for r in by_day],
        ),
        last_runs={kind: Run(**row) if row else None for kind, row in last_runs.items()},
    )


class FeedbackRow(BaseModel):
    id: int
    company_id: int
    verdict: Verdict
    channel: FeedbackChannel
    external_id: str
    created_at: datetime


class UnknownCompanyError(Exception):
    pass


async def add_feedback(
    conn: Connection, company_id: int, verdict: Verdict, channel: FeedbackChannel, external_id: str
) -> tuple[FeedbackRow, bool]:
    """Store feedback once per (channel, external_id); return the row and whether it is new."""
    if not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM companies WHERE id = $1)", company_id):
        raise UnknownCompanyError(company_id)
    row = await conn.fetchrow(
        "INSERT INTO feedback (company_id, verdict, channel, external_id) VALUES ($1, $2, $3, $4) "
        "ON CONFLICT (channel, external_id) DO NOTHING RETURNING *",
        company_id,
        verdict,
        channel,
        external_id,
    )
    if row is not None:
        return FeedbackRow(**row), True
    existing = await conn.fetchrow(
        "SELECT * FROM feedback WHERE channel = $1 AND external_id = $2", channel, external_id
    )
    if existing is None:
        raise LookupError(f"feedback {channel}/{external_id} conflicted but is gone")
    return FeedbackRow(**existing), False
