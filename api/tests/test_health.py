from collections.abc import Iterator
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from lead_radar import db
from lead_radar.config import Settings, get_settings
from lead_radar.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url=SecretStr("postgresql://test:test@db.invalid:5432/test"),
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("ping", "status_code", "body"),
    [
        (AsyncMock(), 200, {"database": "ok"}),
        (AsyncMock(side_effect=db.DatabaseUnavailableError("refused")), 503, {"database": "unavailable"}),
    ],
)
def test_health_reports_database_state(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    ping: AsyncMock,
    status_code: int,
    body: dict[str, str],
) -> None:
    monkeypatch.setattr(db, "ping", ping)

    response = client.get("/health")

    assert response.status_code == status_code
    assert response.json() == body


def test_startup_fails_without_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()

    with pytest.raises(ValidationError), TestClient(app):
        pass
