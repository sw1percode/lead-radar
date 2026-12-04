import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from testcontainers.community.postgres import PostgresContainer

REPO_ROOT = Path(__file__).resolve().parents[3]
INIT_DIR = REPO_ROOT / "infra" / "postgres" / "init"


def _compose_postgres_image() -> str:
    """The image the stack runs, so a version bump in compose is tested automatically."""
    match = re.search(r"image: (postgres:\S+)", (REPO_ROOT / "docker-compose.yml").read_text())
    if match is None:
        raise RuntimeError("no postgres image in docker-compose.yml")
    return match[1]


IMAGE = _compose_postgres_image()
DATABASE = "lead_radar"
SUPERUSER = "lead_radar"
_PASSWORDS = {"superuser": "test-su", "app": "test-app", "ro": "test-ro", "n8n": "test-n8n"}


@dataclass(frozen=True)
class Server:
    host: str
    port: int

    def _dsn(self, user: str, password: str, database: str) -> str:
        return f"postgresql://{user}:{password}@{self.host}:{self.port}/{database}"

    def superuser_dsn(self, database: str = DATABASE) -> str:
        return self._dsn(SUPERUSER, _PASSWORDS["superuser"], database)

    def app_dsn(self, database: str = DATABASE) -> str:
        return self._dsn("lead_radar_app", _PASSWORDS["app"], database)

    def ro_dsn(self, database: str = DATABASE) -> str:
        return self._dsn("lead_radar_ro", _PASSWORDS["ro"], database)


@contextmanager
def postgres_server() -> Iterator[Server]:
    """The production image and init script with test passwords, as `docker compose` would start it.

    testcontainers waits for psql over TCP, which only answers after the init scripts have run.
    """
    container = (
        PostgresContainer(
            IMAGE, username=SUPERUSER, password=_PASSWORDS["superuser"], dbname=DATABASE, driver=None
        )
        .with_envs(
            POSTGRES_APP_PASSWORD=_PASSWORDS["app"],
            POSTGRES_RO_PASSWORD=_PASSWORDS["ro"],
            N8N_DB_PASSWORD=_PASSWORDS["n8n"],
        )
        .with_volume_mapping(str(INIT_DIR), "/docker-entrypoint-initdb.d", "ro")
    )
    with container:
        yield Server(container.get_container_host_ip(), int(container.get_exposed_port(5432)))
