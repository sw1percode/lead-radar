import asyncio
import json

import asyncpg
from asyncpg.pool import PoolConnectionProxy

# Pooled connections are proxies; queries accept either kind.
type Connection = asyncpg.Connection | PoolConnectionProxy


class DatabaseUnavailableError(Exception):
    pass


# Below the 2 s Docker healthcheck probe, so a hung database surfaces as a 503 instead of a probe timeout.
PING_TIMEOUT_S = 1.5
DATABASE_ERRORS = (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError)


async def ping(dsn: str) -> None:
    try:
        async with asyncio.timeout(PING_TIMEOUT_S):
            conn = await asyncpg.connect(dsn)
            try:
                await conn.fetchval("SELECT 1")
            finally:
                await conn.close()
    except DATABASE_ERRORS as exc:
        # TimeoutError has an empty message, so keep the type name for the log.
        raise DatabaseUnavailableError(f"{type(exc).__name__}: {exc}") from exc


async def _init_connection(conn: asyncpg.Connection) -> None:
    # asyncpg returns jsonb as str unless a codec is set.
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


async def create_pool(dsn: str) -> asyncpg.Pool:
    try:
        return await asyncpg.create_pool(dsn, min_size=1, max_size=5, init=_init_connection)
    except DATABASE_ERRORS as exc:
        raise DatabaseUnavailableError(f"{type(exc).__name__}: {exc}") from exc
