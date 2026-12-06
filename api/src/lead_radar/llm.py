"""One LLM interface (ADR 0003): prompts and schemas are shared, adapters only translate the call."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol

import anthropic
from pydantic import BaseModel

from lead_radar.db import Connection
from lead_radar.domain import LlmPurpose

Effort = Literal["low", "medium", "high"]

# USD per million tokens (input, output). docs/cost.md is derived from this table.
PRICES_PER_MTOK: dict[str, tuple[Decimal, Decimal]] = {
    "claude-sonnet-5-5": (Decimal("2"), Decimal("10")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
}


class LlmError(Exception):
    """The model call failed or returned nothing usable; the caller skips this item."""


class BudgetExceededError(LlmError):
    pass


@dataclass(frozen=True)
class LlmResult[T: BaseModel]:
    value: T
    model: str
    input_tokens: int
    output_tokens: int

    @property
    def cost_usd(self) -> Decimal:
        input_price, output_price = PRICES_PER_MTOK.get(self.model, (Decimal(0), Decimal(0)))
        return (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000


class LlmClient(Protocol):
    model: str

    async def structured[T: BaseModel](
        self, system: str, prompt: str, schema: type[T], effort: Effort
    ) -> LlmResult[T]: ...


class ClaudeClient:
    def __init__(self, api_key: str, model: str) -> None:
        self.model = model
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=120.0)

    async def structured[T: BaseModel](
        self, system: str, prompt: str, schema: type[T], effort: Effort
    ) -> LlmResult[T]:
        # Structured outputs instead of a forced tool call: Sonnet 5.5 rejects forced tool_choice with a 400.
        try:
            response = await self._client.messages.parse(
                model=self.model,
                max_tokens=4000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                output_config={"effort": effort},
            )
        except anthropic.APIError as exc:
            raise LlmError(f"{type(exc).__name__}: {exc}") from exc
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise LlmError(f"no structured output, stop_reason={response.stop_reason}")
        return LlmResult(
            value=response.parsed_output,
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )


async def month_spend_usd(conn: Connection) -> Decimal:
    spend: Decimal = await conn.fetchval(
        "SELECT coalesce(sum(cost_usd), 0) FROM llm_calls WHERE created_at >= date_trunc('month', now())"
    )
    return spend


async def call[T: BaseModel](
    conn: Connection,
    llm: LlmClient,
    *,
    purpose: LlmPurpose,
    run_id: int,
    budget_usd: Decimal,
    system: str,
    prompt: str,
    schema: type[T],
    effort: Effort,
) -> LlmResult[T]:
    """Check the monthly budget, call the model and record tokens and cost against the run."""
    if await month_spend_usd(conn) >= budget_usd:
        raise BudgetExceededError(f"monthly LLM budget of ${budget_usd} reached")
    result = await llm.structured(system, prompt, schema, effort)
    await conn.execute(
        "INSERT INTO llm_calls (purpose, model, input_tokens, output_tokens, cost_usd, run_id) "
        "VALUES ($1, $2, $3, $4, $5, $6)",
        purpose,
        result.model,
        result.input_tokens,
        result.output_tokens,
        result.cost_usd,
        run_id,
    )
    return result
