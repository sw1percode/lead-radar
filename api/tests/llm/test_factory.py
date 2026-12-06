from decimal import Decimal

import httpx2
import pytest
from pydantic import SecretStr

from lead_radar.config import Settings
from lead_radar.llm.anthropic import ClaudeClient
from lead_radar.llm.factory import LLMConfigError, build_llm
from lead_radar.llm.openai import OpenAIClient

DSN = SecretStr("postgresql://test:test@db.invalid:5432/test")


async def test_llm_provider_switches_the_client() -> None:
    claude = Settings(database_url=DSN, anthropic_api_key=SecretStr("k"))
    openai = Settings(
        database_url=DSN,
        llm_provider="openai",
        openai_api_key=SecretStr("k"),
        openai_model="gpt-test",
        llm_price_input_usd=Decimal("1"),
        llm_price_output_usd=Decimal("2"),
    )
    async with httpx2.AsyncClient() as http:
        claude_client, claude_model = build_llm(claude, http)
        openai_client, openai_model = build_llm(openai, http)

    assert isinstance(claude_client, ClaudeClient)
    assert claude_model == "claude-sonnet-5-5"
    assert isinstance(openai_client, OpenAIClient)
    assert openai_model == "gpt-test"


@pytest.mark.parametrize(
    "settings",
    [
        Settings(database_url=DSN),
        Settings(
            database_url=DSN, llm_provider="openai", openai_api_key=SecretStr("k"), openai_model="gpt-test"
        ),
        Settings(database_url=DSN, anthropic_api_key=SecretStr("k"), anthropic_model="claude-unpriced"),
    ],
    ids=["no-anthropic-key", "openai-without-price", "unknown-claude-model"],
)
async def test_llm_config_errors_fail_fast(settings: Settings) -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(LLMConfigError):
            build_llm(settings, http)
