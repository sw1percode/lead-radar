from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import pytest

from lead_radar import queries, runs
from lead_radar.aggregate import aggregate, load_signals, save_companies
from lead_radar.collect import insert_signals
from lead_radar.domain import FeedbackChannel, RunKind, RunStatus, Source, Verdict
from lead_radar.profile import load_profile
from lead_radar.sources.base import RawPosting

PROFILE_PATH = Path(__file__).parents[3] / "profiles" / "robomate.yaml"


def posting(external_id: str, org: str, name: str) -> RawPosting:
    return RawPosting(
        source=Source.JOBTECH,
        external_id=external_id,
        company_name=name,
        title="Orderhandläggare",
        url=f"https://arbetsformedlingen.se/platsbanken/annonser/{external_id}",
        country="SE",
        location="Göteborg",
        posted_at=datetime.now(UTC),
        is_routine=True,
        org_number=org,
        company_url="https://www.nordfrakt.se",
        role_id="iWcY_mko_rq2",
        role="Purchasing or order assistant",
    )


async def test_collected_signals_become_leads_with_feedback(conn: asyncpg.Connection) -> None:
    run, execute = await runs.start_run(conn, RunKind.COLLECT, "collect-2026-12-06")
    assert execute
    postings = [posting("1", "5560000002", "Nordfrakt AB"), posting("2", "5560000002", "Nordfrakt AB")]

    assert await insert_signals(conn, postings, run.id) == 2
    assert await insert_signals(conn, postings, run.id) == 0

    leads = aggregate(await load_signals(conn, 14), [])
    company_id = (await save_companies(conn, leads))["5560000002"]
    page, total = await queries.list_leads(conn, queries.LeadFilters(no_verdict=True), 50, 0)
    assert total == 1
    assert page[0].org_number == "5560000002"
    assert page[0].routine_signal_count == 2

    feedback, created = await queries.add_feedback(
        conn, company_id, Verdict.TAKE, FeedbackChannel.TELEGRAM, "cbq-1"
    )
    _, created_again = await queries.add_feedback(
        conn, company_id, Verdict.TAKE, FeedbackChannel.TELEGRAM, "cbq-1"
    )
    assert (created, created_again) == (True, False)

    detail = await queries.get_lead(conn, company_id)
    assert detail is not None
    assert detail.verdict == Verdict.TAKE
    assert len(detail.signals) == 2

    stats = await queries.stats(conn, "Robomate", 70, 10.0)
    assert stats.funnel.companies == 1
    assert stats.funnel.taken == 1
    assert feedback.company_id == company_id


async def test_excluded_companies_are_kept_but_hidden(conn: asyncpg.Connection) -> None:
    run, _ = await runs.start_run(conn, RunKind.COLLECT, "collect-excluded")
    await insert_signals(
        conn,
        [
            posting("1", "5560000002", "Nordfrakt AB"),
            posting("2", "5560000004", "Releasy Customer Management AB"),
        ],
        run.id,
    )
    rules = load_profile(PROFILE_PATH).exclusion_rules

    ids = await save_companies(conn, aggregate(await load_signals(conn, 14), rules))

    page, total = await queries.list_leads(conn, queries.LeadFilters(), 50, 0)
    assert (total, [lead.org_number for lead in page]) == (1, ["5560000002"])
    assert await queries.get_lead(conn, ids["5560000004"]) is None
    reason = await conn.fetchval("SELECT excluded_reason FROM companies WHERE id = $1", ids["5560000004"])
    assert reason == "Contact centre or BPO: customer management"
    assert (await queries.stats(conn, "Robomate", 70, 10.0)).funnel.companies == 1

    # The flag follows the rules: a later run without them clears it.
    await save_companies(conn, aggregate(await load_signals(conn, 14), []))
    assert (await queries.list_leads(conn, queries.LeadFilters(), 50, 0))[1] == 2


async def test_run_key_is_idempotent(conn: asyncpg.Connection) -> None:
    run, _ = await runs.start_run(conn, RunKind.COLLECT, "collect-day")
    with pytest.raises(runs.RunConflictError):
        await runs.start_run(conn, RunKind.COLLECT, "collect-other-day")
    await runs.finish_run(conn, run.id, {"fetched": 1}, None)

    again, execute = await runs.start_run(conn, RunKind.COLLECT, "collect-day")

    assert (again.id, again.status, execute) == (run.id, RunStatus.SUCCEEDED, False)
    with pytest.raises(runs.RunKeyMismatchError):
        await runs.start_run(conn, RunKind.PROCESS, "collect-day")
