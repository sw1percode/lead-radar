from pathlib import Path
from unittest.mock import AsyncMock

import asyncpg
import pytest

from lead_radar.migrate import Migration, MigrationError, load_migrations, main, migrate


def test_missing_migrations_directory_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(MigrationError):
        load_migrations(tmp_path)


async def test_unreachable_database_is_a_migration_error() -> None:
    with pytest.raises(MigrationError, match="cannot connect"):
        await migrate("postgresql://nobody:nothing@127.0.0.1:1/none", load_migrations())


async def test_connection_lost_mid_run_is_a_migration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = AsyncMock()
    conn.fetch.side_effect = asyncpg.ConnectionDoesNotExistError("connection lost")
    monkeypatch.setattr(asyncpg, "connect", AsyncMock(return_value=conn))

    with pytest.raises(MigrationError, match="ConnectionDoesNotExistError"):
        await migrate("postgresql://test@db.invalid/test", [Migration("0001_x", "SELECT 1")])
    conn.close.assert_awaited_once()


def test_main_exits_non_zero_when_migration_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing(*_: object) -> list[str]:
        raise MigrationError("0001_initial: boom")

    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@db.invalid:5432/test")
    monkeypatch.setattr("lead_radar.migrate.migrate", failing)

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == 1
