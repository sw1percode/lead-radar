import re
from datetime import UTC, datetime
from enum import StrEnum
from types import NoneType
from typing import Any, get_args

import asyncpg
import pytest
from pydantic import BaseModel

from lead_radar.domain import (
    Company,
    Enrichment,
    Feedback,
    FeedbackChannel,
    LlmCall,
    LlmPurpose,
    Run,
    RunKind,
    RunStatus,
    Score,
    Signal,
    Source,
    Verdict,
)


@pytest.mark.parametrize(
    ("table", "column", "enum"),
    [
        ("runs", "kind", RunKind),
        ("runs", "status", RunStatus),
        ("signals", "source", Source),
        ("llm_calls", "purpose", LlmPurpose),
        ("feedback", "verdict", Verdict),
        ("feedback", "channel", FeedbackChannel),
    ],
)
async def test_check_constraints_match_enums(
    conn: asyncpg.Connection, table: str, column: str, enum: type[StrEnum]
) -> None:
    definitions = await conn.fetch(
        "SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint"
        " WHERE conrelid = $1::regclass AND contype = 'c'",
        table,
    )
    # Postgres renders `kind IN ('a', 'b')` as `(kind = ANY (ARRAY['a'::text, 'b'::text]))`.
    allowed_by_column = {
        match[1]: set(re.findall(r"'(\w+)'::text", match[2]))
        for row in definitions
        if (match := re.search(r"\((\w+) = ANY \(ARRAY\[(.+?)\]", row["def"]))
    }

    assert allowed_by_column.get(column) == {member.value for member in enum}


@pytest.mark.parametrize(
    ("table", "model"),
    [
        ("runs", Run),
        ("companies", Company),
        ("signals", Signal),
        ("enrichments", Enrichment),
        ("scores", Score),
        ("llm_calls", LlmCall),
        ("feedback", Feedback),
    ],
)
async def test_models_have_the_table_columns(
    conn: asyncpg.Connection, table: str, model: type[BaseModel]
) -> None:
    columns = await conn.fetch(
        "SELECT column_name, is_nullable = 'YES' AS nullable FROM information_schema.columns"
        " WHERE table_schema = 'public' AND table_name = $1",
        table,
    )
    optional = {name for name, field in model.model_fields.items() if NoneType in get_args(field.annotation)}

    assert {row["column_name"] for row in columns} == set(model.model_fields)
    assert {row["column_name"] for row in columns if row["nullable"]} == optional


async def insert(conn: asyncpg.Connection, table: str, **values: Any) -> asyncpg.Record:
    names = ", ".join(values)
    params = ", ".join(f"${i}" for i in range(1, len(values) + 1))
    row = await conn.fetchrow(
        f"INSERT INTO {table} ({names}) VALUES ({params}) RETURNING *", *values.values()
    )
    assert row is not None
    return row


async def test_rows_load_into_domain_models(conn: asyncpg.Connection) -> None:
    run = await insert(conn, "runs", kind="collect", idempotency_key="collect:2026-12-04")
    company = await insert(conn, "companies", name="Acme", name_key="acme", country="UA")
    signal = await insert(
        conn,
        "signals",
        source="dou",
        external_id="1",
        company_name="Acme",
        company_id=company["id"],
        title="Data entry operator",
        url="https://example.com/1",
        country="UA",
        run_id=run["id"],
    )
    enrichment = await insert(
        conn,
        "enrichments",
        company_id=company["id"],
        website="https://acme.example",
        facts={"employees": 40},
        pages_fetched=3,
        content_hash="h1",
        run_id=run["id"],
    )
    score = await insert(
        conn,
        "scores",
        company_id=company["id"],
        input_hash="h1",
        score=72,
        reasons=["three data entry roles"],
        service="document processing",
        roi_monthly_usd=1800,
        model="claude-sonnet-5-5",
        run_id=run["id"],
    )
    llm_call = await insert(
        conn,
        "llm_calls",
        purpose="scoring",
        model="claude-sonnet-5-5",
        input_tokens=1200,
        output_tokens=300,
        cost_usd=0.0054,
        run_id=run["id"],
    )
    feedback = await insert(
        conn, "feedback", company_id=company["id"], verdict="take", channel="telegram", external_id="cb-1"
    )

    Run.model_validate(dict(run))
    Company.model_validate(dict(company))
    Signal.model_validate(dict(signal))
    Enrichment.model_validate(dict(enrichment))
    Score.model_validate(dict(score))
    LlmCall.model_validate(dict(llm_call))
    Feedback.model_validate(dict(feedback))


async def test_duplicate_posting_is_rejected(conn: asyncpg.Connection) -> None:
    run = await insert(conn, "runs", kind="collect", idempotency_key="k")
    posting = {
        "source": "jobtech",
        "external_id": "42",
        "company_name": "Acme AB",
        "title": "Order processing",
        "url": "https://example.com/42",
        "country": "SE",
        "run_id": run["id"],
    }
    await insert(conn, "signals", **posting)

    with pytest.raises(asyncpg.UniqueViolationError):
        async with conn.transaction():
            await insert(conn, "signals", **posting)


@pytest.mark.parametrize(
    ("table", "values"),
    [
        pytest.param(
            "companies", {"name": "Acme", "name_key": "acme", "country": "ukraine"}, id="country-not-iso"
        ),
        pytest.param(
            "companies",
            {"name": "Acme", "name_key": "acme", "country": "UA", "domain": "Acme.example"},
            id="domain-not-lowercase",
        ),
        pytest.param(
            "runs",
            {"kind": "collect", "idempotency_key": "k", "status": "succeeded"},
            id="succeeded-without-finish",
        ),
        pytest.param(
            "runs",
            {"kind": "collect", "idempotency_key": "k", "finished_at": datetime.now(UTC)},
            id="running-with-finish",
        ),
        pytest.param(
            "runs", {"kind": "collect", "idempotency_key": "k", "error": "boom"}, id="running-with-error"
        ),
        pytest.param(
            "runs",
            {"kind": "collect", "idempotency_key": "k", "status": "failed", "finished_at": datetime.now(UTC)},
            id="failed-without-error",
        ),
        pytest.param(
            "runs", {"kind": "collect", "idempotency_key": "k", "stats": [1]}, id="stats-not-object"
        ),
    ],
)
async def test_invalid_rows_are_rejected(
    conn: asyncpg.Connection, table: str, values: dict[str, Any]
) -> None:
    with pytest.raises(asyncpg.CheckViolationError):
        await insert(conn, table, **values)


SCORE = {"input_hash": "h", "score": 50, "reasons": [], "service": "rpa", "model": "m"}
ENRICHMENT = {"website": "https://acme.example", "facts": {}, "pages_fetched": 1, "content_hash": "h"}


@pytest.mark.parametrize(
    ("table", "values"),
    [
        pytest.param("scores", SCORE | {"score": 101}, id="score-above-100"),
        pytest.param("scores", SCORE | {"reasons": {"why": "object"}}, id="reasons-not-array"),
        pytest.param("enrichments", ENRICHMENT | {"facts": ["array"]}, id="facts-not-object"),
    ],
)
async def test_invalid_company_results_are_rejected(
    conn: asyncpg.Connection, table: str, values: dict[str, Any]
) -> None:
    run = await insert(conn, "runs", kind="process", idempotency_key="k")
    company = await insert(conn, "companies", name="Acme", name_key="acme", country="PL")

    with pytest.raises(asyncpg.CheckViolationError):
        await insert(conn, table, company_id=company["id"], run_id=run["id"], **values)


async def test_company_update_moves_the_sync_marker(conn: asyncpg.Connection) -> None:
    long_ago = datetime(2000, 1, 1, tzinfo=UTC)
    company = await insert(conn, "companies", name="Acme", name_key="acme", country="UA", updated_at=long_ago)

    await conn.execute("UPDATE companies SET domain = 'acme.example' WHERE id = $1", company["id"])

    updated_at = await conn.fetchval("SELECT updated_at FROM companies WHERE id = $1", company["id"])
    assert updated_at == await conn.fetchval("SELECT now()")


async def test_no_op_update_keeps_the_sync_marker(conn: asyncpg.Connection) -> None:
    long_ago = datetime(2000, 1, 1, tzinfo=UTC)
    company = await insert(conn, "companies", name="Acme", name_key="acme", country="UA", updated_at=long_ago)

    await conn.execute("UPDATE companies SET name = name WHERE id = $1", company["id"])

    assert await conn.fetchval("SELECT updated_at FROM companies WHERE id = $1", company["id"]) == long_ago
