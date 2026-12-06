from typing import Any

import asyncpg

from lead_radar.db import Connection
from lead_radar.domain import Run, RunKind, RunStatus

# A run still "running" after this long belongs to a process that died; it must not block new runs.
ABANDONED_AFTER = "1 hour"
_LOCK_BASE = 0x1EAD_0000


class RunConflictError(Exception):
    """Another run of the same kind is in progress."""


class RunKeyMismatchError(Exception):
    """The idempotency key is already used by a run of another kind."""


async def start_run(conn: Connection, kind: RunKind, key: str) -> tuple[Run, bool]:
    """Return the run for `key` and whether the caller must execute it.

    A succeeded run is returned as is; a failed one restarts under the same id.
    """
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock($1)", _LOCK_BASE + list(RunKind).index(kind))
        await conn.execute(
            "UPDATE runs SET status = 'failed', error = 'abandoned', finished_at = now() "
            f"WHERE kind = $1 AND status = 'running' AND started_at < now() - interval '{ABANDONED_AFTER}'",
            kind,
        )
        existing = await conn.fetchrow("SELECT * FROM runs WHERE idempotency_key = $1", key)
        if existing is not None and existing["kind"] != kind:
            raise RunKeyMismatchError(f"key {key!r} belongs to a {existing['kind']} run")
        if existing is not None and existing["status"] == RunStatus.SUCCEEDED:
            return Run(**existing), False
        if await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM runs WHERE kind = $1 AND status = 'running')", kind
        ):
            raise RunConflictError(f"a {kind} run is already running")
        if existing is not None:
            row = await conn.fetchrow(
                "UPDATE runs SET status = 'running', error = NULL, finished_at = NULL, stats = '{}', "
                "started_at = now() WHERE id = $1 RETURNING *",
                existing["id"],
            )
        else:
            row = await conn.fetchrow(
                "INSERT INTO runs (kind, idempotency_key) VALUES ($1, $2) RETURNING *", kind, key
            )
    return _to_run(row), True


async def finish_run(conn: Connection, run_id: int, stats: dict[str, int], error: str | None) -> Run:
    row = await conn.fetchrow(
        "UPDATE runs SET status = $2, stats = $3, error = $4, finished_at = now() WHERE id = $1 RETURNING *",
        run_id,
        RunStatus.FAILED if error else RunStatus.SUCCEEDED,
        stats,
        error,
    )
    return _to_run(row)


async def get_run(conn: Connection, run_id: int) -> Run | None:
    row = await conn.fetchrow("SELECT * FROM runs WHERE id = $1", run_id)
    return Run(**row) if row else None


async def list_runs(
    conn: Connection, kind: RunKind | None, status: RunStatus | None, limit: int, offset: int
) -> tuple[list[Run], int]:
    where = "($1::text IS NULL OR kind = $1) AND ($2::text IS NULL OR status = $2)"
    rows = await conn.fetch(
        f"SELECT * FROM runs WHERE {where} ORDER BY started_at DESC, id DESC LIMIT $3 OFFSET $4",
        kind,
        status,
        limit,
        offset,
    )
    total: Any = await conn.fetchval(f"SELECT count(*) FROM runs WHERE {where}", kind, status)
    return [Run(**row) for row in rows], int(total)


def _to_run(row: asyncpg.Record | None) -> Run:
    if row is None:
        raise LookupError("run row vanished inside its own transaction")
    return Run(**row)
