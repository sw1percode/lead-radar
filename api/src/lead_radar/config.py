import logging
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: SecretStr
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Without a token every write endpoint answers 401.
    api_token: SecretStr | None = None
    profile_path: Path = Path("profiles/robomate.yaml")
    http_user_agent: str = "LeadRadarBot/0.1 (+https://github.com/sw1percode/lead-radar)"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    llm_monthly_budget_usd: Decimal = Decimal(10)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def configure_logging(settings: Settings) -> None:
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
