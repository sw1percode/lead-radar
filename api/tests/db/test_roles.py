from collections.abc import Callable

import asyncpg
import pytest

from tests.db.postgres import Server


async def test_app_role_is_not_a_superuser(conn: asyncpg.Connection) -> None:
    assert await conn.fetchval("SELECT rolsuper FROM pg_roles WHERE rolname = current_user") is False

    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await conn.execute("CREATE ROLE intruder")


async def test_read_only_role_reads_app_tables_but_cannot_write(server: Server) -> None:
    ro = await asyncpg.connect(server.ro_dsn())
    try:
        assert await ro.fetchval("SELECT count(*) FROM companies") == 0

        # default_transaction_read_only is only a default the role can switch off; grants are the guard.
        await ro.execute("SET default_transaction_read_only = off")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await ro.execute("INSERT INTO runs (kind, idempotency_key) VALUES ('collect', 'ro')")
    finally:
        await ro.close()


@pytest.mark.parametrize("database", ["postgres", "n8n"])
@pytest.mark.parametrize("role_dsn", [Server.app_dsn, Server.ro_dsn], ids=["app", "ro"])
async def test_app_roles_cannot_reach_other_databases(
    server: Server, role_dsn: Callable[[Server, str], str], database: str
) -> None:
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await asyncpg.connect(role_dsn(server, database))
