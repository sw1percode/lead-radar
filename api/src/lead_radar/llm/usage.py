from decimal import Decimal

from pydantic import BaseModel

from lead_radar.db import Connection
from lead_radar.domain import LlmPurpose
from lead_radar.llm.base import Completion, LLMClient, LLMError


class BudgetExceededError(LLMError):
    pass


async def month_spend_usd(conn: Connection) -> Decimal:
    spend: Decimal = await conn.fetchval(
        "SELECT coalesce(sum(cost_usd), 0) FROM llm_calls WHERE created_at >= date_trunc('month', now())"
    )
    return spend


async def recorded_complete[T: BaseModel](
    conn: Connection,
    llm: LLMClient,
    *,
    purpose: LlmPurpose,
    run_id: int,
    budget_usd: Decimal,
    system: str,
    prompt: str,
    schema: type[T],
) -> Completion[T]:
    """Check the monthly budget, call the model and record tokens and cost against the run."""
    if await month_spend_usd(conn) >= budget_usd:
        raise BudgetExceededError(f"monthly LLM budget of ${budget_usd} reached")
    completion = await llm.complete(system=system, prompt=prompt, schema=schema)
    await conn.execute(
        "INSERT INTO llm_calls (purpose, model, input_tokens, output_tokens, cost_usd, run_id) "
        "VALUES ($1, $2, $3, $4, $5, $6)",
        purpose,
        completion.model,
        completion.input_tokens,
        completion.output_tokens,
        completion.cost_usd,
        run_id,
    )
    return completion
