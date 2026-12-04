import asyncio
from collections.abc import AsyncIterator

import asyncpg
import pytest

from lead_radar.migrate import LOCK_KEY, Migration, MigrationError, load_migrations, migrate
from tests.db.postgres import Server


@pytest.fixture
async def empty_db(server: Server) -> AsyncIterator[str]:
    """DSN of a new, empty database owned by the app role."""
    admin = await asyncpg.connect(server.superuser_dsn())
    await admin.execute("CREATE DATABASE migrate_check OWNER lead_radar_app")
    try:
        yield server.app_dsn("migrate_check")
    finally:
        await admin.execute("DROP DATABASE migrate_check WITH (FORCE)")
        await admin.close()


async def applied_versions(dsn: str) -> list[str]:
    conn = await asyncpg.connect(dsn)
    try:
        return [
            row["version"] for row in await conn.fetch("SELECT version FROM schema_migrations ORDER BY 1")
        ]
    finally:
        await conn.close()


async def test_concurrent_runs_apply_each_migration_once(empty_db: str) -> None:
    migrations = load_migrations()

    results = await asyncio.gather(migrate(empty_db, migrations), migrate(empty_db, migrations))

    assert sorted(results) == [[], [m.version for m in migrations]]
    assert await migrate(empty_db, migrations) == []


async def test_failed_migration_is_rolled_back(empty_db: str) -> None:
    migrations = [
        Migration("0001_ok", "CREATE TABLE kept (id int)"),
        Migration("0002_broken", "CREATE TABLE dropped (id int); SELECT 1 / 0"),
    ]

    with pytest.raises(MigrationError, match="0002_broken"):
        await migrate(empty_db, migrations)

    assert await applied_versions(empty_db) == ["0001_ok"]
    conn = await asyncpg.connect(empty_db)
    try:
        assert await conn.fetchval("SELECT to_regclass('dropped')") is None
    finally:
        await conn.close()


async def test_migration_numbered_before_an_applied_one_is_refused(empty_db: str) -> None:
    await migrate(empty_db, [Migration("0002_later", "SELECT 1")])

    with pytest.raises(MigrationError, match="renumber"):
        await migrate(empty_db, [Migration("0001_earlier", "SELECT 1"), Migration("0002_later", "SELECT 1")])


async def test_waiting_for_another_migrator_times_out(empty_db: str) -> None:
    holder = await asyncpg.connect(empty_db)
    try:
        await holder.execute("SELECT pg_advisory_lock($1)", LOCK_KEY)

        with pytest.raises(MigrationError, match="another process"):
            await migrate(empty_db, load_migrations(), lock_timeout="100ms")
    finally:
        await holder.close()
