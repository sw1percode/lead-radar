import logging
import secrets
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Literal, Self

import asyncpg
import httpx2
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, model_validator

from lead_radar import queries, runs
from lead_radar.collect import collect
from lead_radar.config import Settings, get_settings
from lead_radar.db import Connection
from lead_radar.domain import Country, FeedbackChannel, Run, RunKind, RunStatus, Source, Verdict
from lead_radar.process import Pipeline
from lead_radar.profile import Profile

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppState:
    """Built once in the lifespan and shared by all requests."""

    pool: asyncpg.Pool
    http: httpx2.AsyncClient
    profile: Profile
    pipeline: Pipeline


def app_state(request: Request) -> AppState:
    state: AppState = request.app.state.lead_radar
    return state


async def connection(state: Annotated[AppState, Depends(app_state)]) -> AsyncIterator[Connection]:
    async with state.pool.acquire() as conn:
        yield conn


_bearer = HTTPBearer(auto_error=False)


def require_token(
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    expected = settings.api_token.get_secret_value() if settings.api_token else None
    if not expected or credentials is None or not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing token")


router = APIRouter(prefix="/api")
Conn = Annotated[Connection, Depends(connection)]
State = Annotated[AppState, Depends(app_state)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


class Page[T](BaseModel):
    items: list[T]
    total: int


class RunRequest(BaseModel):
    kind: RunKind
    idempotency_key: str = Field(min_length=1, max_length=200)
    # Process runs only: reuse stored enrichments and cached scores, fetch no sites (a re-score).
    stored_only: bool = False

    @model_validator(mode="after")
    def _stored_only_is_for_process(self) -> Self:
        if self.stored_only and self.kind != RunKind.PROCESS:
            raise ValueError("stored_only applies to process runs only")
        return self


@router.post("/runs", dependencies=[Depends(require_token)])
async def post_run(body: RunRequest, state: State) -> Run:
    async with state.pool.acquire() as conn:
        try:
            run, execute = await runs.start_run(conn, body.kind, body.idempotency_key)
        except runs.RunConflictError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        except runs.RunKeyMismatchError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if not execute:
        return run
    stats: dict[str, int] = {}
    error = None
    try:
        if body.kind == RunKind.COLLECT:
            async with state.pool.acquire() as conn:
                stats = await collect(conn, state.http, state.profile, run.id, datetime.now(UTC))
        else:
            stats = await state.pipeline.process(run.id, fetch_sites=not body.stored_only)
    except Exception as exc:
        # The run boundary: whatever broke, the run must end "failed" instead of blocking the next one.
        logger.exception("%s run %s failed", body.kind, run.id)
        error = f"{type(exc).__name__}: {exc}"[:1000]
    async with state.pool.acquire() as conn:
        return await runs.finish_run(conn, run.id, stats, error)


@router.get("/runs")
async def list_runs(
    conn: Conn,
    kind: RunKind | None = None,
    status_: Annotated[RunStatus | None, Query(alias="status")] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> Page[Run]:
    items, total = await runs.list_runs(conn, kind, status_, limit, offset)
    return Page(items=items, total=total)


@router.get("/runs/{run_id}")
async def get_run(run_id: int, conn: Conn) -> Run:
    run = await runs.get_run(conn, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "run not found")
    return run


@router.get("/leads")
async def list_leads(
    conn: Conn,
    min_score: Annotated[int | None, Query(ge=0, le=100)] = None,
    country: Country | None = None,
    source: Source | None = None,
    verdict: Literal["take", "not_ours", "none"] | None = None,
    scored_since: datetime | None = None,
    changed_since: datetime | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> Page[queries.LeadSummary]:
    filters = queries.LeadFilters(
        min_score=min_score,
        country=country,
        source=source,
        verdict=Verdict(verdict) if verdict not in (None, "none") else None,
        no_verdict=verdict == "none",
        scored_since=scored_since,
        changed_since=changed_since,
    )
    items, total = await queries.list_leads(conn, filters, limit, offset)
    return Page(items=items, total=total)


@router.get("/leads/{company_id}")
async def get_lead(company_id: int, conn: Conn) -> queries.LeadDetail:
    lead = await queries.get_lead(conn, company_id)
    if lead is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lead not found")
    return lead


class FeedbackRequest(BaseModel):
    company_id: int
    verdict: Verdict
    channel: FeedbackChannel
    external_id: str = Field(min_length=1, max_length=200)


@router.post("/feedback", dependencies=[Depends(require_token)], status_code=status.HTTP_201_CREATED)
async def post_feedback(body: FeedbackRequest, conn: Conn, response: Response) -> queries.FeedbackRow:
    try:
        row, created = await queries.add_feedback(
            conn, body.company_id, body.verdict, body.channel, body.external_id
        )
    except queries.UnknownCompanyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company not found") from exc
    if not created:
        response.status_code = status.HTTP_200_OK
    return row


@router.get("/stats")
async def get_stats(
    conn: Conn, state: State, settings: Annotated[Settings, Depends(get_settings)]
) -> queries.Stats:
    return await queries.stats(
        conn, state.profile.agency, state.profile.hot_threshold, float(settings.llm_monthly_budget_usd)
    )
