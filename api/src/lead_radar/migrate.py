import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import asyncpg

from lead_radar.config import configure_logging, get_settings
from lead_radar.db import DATABASE_ERRORS

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
# Any constant works; it only has to be the same for every process that migrates this database.
LOCK_KEY = 0x1EAD_4ADA

logger = logging.getLogger(__name__)


class MigrationError(Exception):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    sql: str


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations = sorted(
        (Migration(path.stem, path.read_text()) for path in directory.glob("*.sql")), key=lambda m: m.version
    )
    if not migrations:
        raise MigrationError(f"no migrations in {directory}")
    return migrations


async def migrate(dsn: str, migrations: Sequence[Migration], lock_timeout: str = "30s") -> list[str]:
    """Apply pending migrations in version order and return their versions.

    Each migration runs in its own transaction, so it must not contain BEGIN/COMMIT or statements that cannot
    run in a transaction (CREATE INDEX CONCURRENTLY). Applied files are never edited; fix forward.
    `lock_timeout` makes a run fail instead of hanging behind another migrator or a long transaction.
    """
    try:
        conn = await asyncpg.connect(dsn, server_settings={"lock_timeout": lock_timeout})
    except DATABASE_ERRORS as exc:
        raise MigrationError(f"cannot connect: {type(exc).__name__}: {exc}") from exc
    try:
        await _lock(conn)
        applied = await _applied_versions(conn)
        pending = sorted((m for m in migrations if m.version not in applied), key=lambda m: m.version)
        latest = max(applied, default="")
        if pending and pending[0].version < latest:
            raise MigrationError(f"{pending[0].version} sorts before the applied {latest}; renumber it")
        for migration in pending:
            await _apply(conn, migration)
        return [migration.version for migration in pending]
    except DATABASE_ERRORS as exc:
        raise MigrationError(f"{type(exc).__name__}: {exc}") from exc
    finally:
        await conn.close()


async def _lock(conn: asyncpg.Connection) -> None:
    # Serializes concurrent starts (two containers, a test run) on the same database.
    try:
        await conn.execute("SELECT pg_advisory_lock($1)", LOCK_KEY)
    except asyncpg.LockNotAvailableError as exc:
        raise MigrationError("another process is migrating this database") from exc


async def _applied_versions(conn: asyncpg.Connection) -> set[str]:
    await conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
    )
    return {row["version"] for row in await conn.fetch("SELECT version FROM schema_migrations")}


async def _apply(conn: asyncpg.Connection, migration: Migration) -> None:
    try:
        async with conn.transaction():
            await conn.execute(migration.sql)
            await conn.execute("INSERT INTO schema_migrations (version) VALUES ($1)", migration.version)
    except DATABASE_ERRORS as exc:
        raise MigrationError(f"{migration.version}: {type(exc).__name__}: {exc}") from exc
    logger.info("applied migration %s", migration.version)


def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    try:
        applied = asyncio.run(migrate(settings.database_url.get_secret_value(), load_migrations()))
    except MigrationError as exc:
        logger.error("migration failed: %s", exc)
        raise SystemExit(1) from exc
    logger.info("database is up to date (%d new migration(s))", len(applied))


if __name__ == "__main__":
    main()
