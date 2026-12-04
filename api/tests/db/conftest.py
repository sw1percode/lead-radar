import asyncio
import json
from collections.abc import AsyncIterator, Iterator

import asyncpg
import pytest

from lead_radar.migrate import load_migrations, migrate
from tests.db.postgres import Server, postgres_server


@pytest.fixture(scope="session")
def server() -> Iterator[Server]:
    with postgres_server() as server:
        asyncio.run(migrate(server.app_dsn(), load_migrations()))
        yield server


@pytest.fixture
async def conn(server: Server) -> AsyncIterator[asyncpg.Connection]:
    """A connection as the app role inside a transaction that is rolled back after the test."""
    connection = await asyncpg.connect(server.app_dsn())
    # asyncpg returns jsonb as str unless a codec is set.
    await connection.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
    transaction = connection.transaction()
    await transaction.start()
    try:
        yield connection
    finally:
        await transaction.rollback()
        await connection.close()
