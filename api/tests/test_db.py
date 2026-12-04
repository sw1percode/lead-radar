from unittest.mock import AsyncMock

import asyncpg
import pytest

from lead_radar import db

DSN = "postgresql://test:test@db.invalid:5432/test"


@pytest.mark.parametrize(
    "error",
    [OSError("connection refused"), TimeoutError(), asyncpg.InvalidPasswordError("bad password")],
)
async def test_ping_wraps_connect_errors(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    monkeypatch.setattr(asyncpg, "connect", AsyncMock(side_effect=error))

    with pytest.raises(db.DatabaseUnavailableError):
        await db.ping(DSN)


async def test_ping_wraps_query_errors_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = AsyncMock()
    conn.fetchval.side_effect = asyncpg.ConnectionDoesNotExistError("connection lost")
    monkeypatch.setattr(asyncpg, "connect", AsyncMock(return_value=conn))

    with pytest.raises(db.DatabaseUnavailableError):
        await db.ping(DSN)
    conn.close.assert_awaited_once()


async def test_ping_closes_connection_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = AsyncMock()
    monkeypatch.setattr(asyncpg, "connect", AsyncMock(return_value=conn))

    await db.ping(DSN)
    conn.close.assert_awaited_once()
