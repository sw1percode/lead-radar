from collections.abc import Iterator

import pytest

from lead_radar.config import get_settings


@pytest.fixture(autouse=True)
def fresh_settings() -> Iterator[None]:
    """Settings are cached per process; each test reads the environment it sets up."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
