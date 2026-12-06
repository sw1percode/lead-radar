from datetime import datetime, timedelta

import httpx2

from lead_radar.db import Connection
from lead_radar.profile import Profile
from lead_radar.sources.base import RawPosting
from lead_radar.sources.http import SourceClient
from lead_radar.sources.jobtech import MIN_INTERVAL_S, JobTechConnector

_INSERT_SIGNAL = """
INSERT INTO signals (source, external_id, company_name, title, url, country, location, posted_at, is_routine,
                     org_number, company_url, role_id, role, vacancies, run_id)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
ON CONFLICT (source, external_id) DO NOTHING
RETURNING id
"""


async def collect(
    conn: Connection, http: httpx2.AsyncClient, profile: Profile, run_id: int, now: datetime
) -> dict[str, int]:
    connector = JobTechConnector([g.id for g in profile.jobtech.occupation_groups], profile.jobtech.max_ads)
    since = now - timedelta(days=profile.jobtech.lookback_days)
    postings = await connector.fetch(SourceClient(http, MIN_INTERVAL_S), since)
    return {"fetched": len(postings), "new_signals": await insert_signals(conn, postings, run_id)}


async def insert_signals(conn: Connection, postings: list[RawPosting], run_id: int) -> int:
    """Insert postings not seen before and return how many were new."""
    new = 0
    async with conn.transaction():
        for p in postings:
            row_id = await conn.fetchval(
                _INSERT_SIGNAL,
                p.source,
                p.external_id,
                p.company_name,
                p.title,
                p.url,
                p.country,
                p.location,
                p.posted_at,
                p.is_routine,
                p.org_number,
                p.company_url,
                p.role_id,
                p.role,
                p.vacancies,
                run_id,
            )
            new += row_id is not None
    return new
