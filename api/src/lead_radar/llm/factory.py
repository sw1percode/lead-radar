from decimal import Decimal

import httpx2

from lead_radar.config import Settings
from lead_radar.llm.anthropic import ClaudeClient
from lead_radar.llm.base import LLMClient, TokenPrice
from lead_radar.llm.openai import OpenAIClient

# USD per million tokens. docs/cost.md is derived from this table; other models need LLM_PRICE_* in .env.
CLAUDE_PRICES = {
    "claude-sonnet-5-5": TokenPrice(Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": TokenPrice(Decimal("0.10"), Decimal("0.50")),
    "claude-opus-5-5": TokenPrice(Decimal("4"), Decimal("20")),
}


class LLMConfigError(Exception):
    pass


def build_llm(settings: Settings, http: httpx2.AsyncClient) -> tuple[LLMClient, str]:
    """The client chosen by LLM_PROVIDER and its model name, which keys the scoring cache."""
    if settings.llm_provider == "openai":
        if not settings.openai_api_key or not settings.openai_model:
            raise LLMConfigError("LLM_PROVIDER=openai needs OPENAI_API_KEY and OPENAI_MODEL")
        price = _override_price(settings)
        if price is None:
            raise LLMConfigError("LLM_PROVIDER=openai needs LLM_PRICE_INPUT_USD and LLM_PRICE_OUTPUT_USD")
        key = settings.openai_api_key.get_secret_value()
        return OpenAIClient(http, key, settings.openai_model, price), settings.openai_model
    if not settings.anthropic_api_key:
        raise LLMConfigError("LLM_PROVIDER=anthropic needs ANTHROPIC_API_KEY")
    price = _override_price(settings) or CLAUDE_PRICES.get(settings.anthropic_model)
    if price is None:
        raise LLMConfigError(f"no price for {settings.anthropic_model}: set LLM_PRICE_INPUT_USD/OUTPUT_USD")
    key = settings.anthropic_api_key.get_secret_value()
    return ClaudeClient(key, settings.anthropic_model, price), settings.anthropic_model


def _override_price(settings: Settings) -> TokenPrice | None:
    if settings.llm_price_input_usd is None or settings.llm_price_output_usd is None:
        return None
    return TokenPrice(settings.llm_price_input_usd, settings.llm_price_output_usd)
