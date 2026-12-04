import asyncio

import asyncpg


class DatabaseUnavailableError(Exception):
    pass


# Below the 2 s Docker healthcheck probe, so a hung database surfaces as a 503 instead of a probe timeout.
PING_TIMEOUT_S = 1.5
_CONNECTION_ERRORS = (OSError, TimeoutError, asyncpg.PostgresError, asyncpg.InterfaceError)


async def ping(dsn: str) -> None:
    try:
        async with asyncio.timeout(PING_TIMEOUT_S):
            conn = await asyncpg.connect(dsn)
            try:
                await conn.fetchval("SELECT 1")
            finally:
                await conn.close()
    except _CONNECTION_ERRORS as exc:
        # TimeoutError has an empty message, so keep the type name for the log.
        raise DatabaseUnavailableError(f"{type(exc).__name__}: {exc}") from exc
