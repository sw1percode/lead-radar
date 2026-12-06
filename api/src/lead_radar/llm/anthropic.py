"""Claude adapter (LLM_PROVIDER=anthropic): structured outputs validated against the Pydantic schema."""

from typing import Literal

import anthropic
from pydantic import BaseModel

from lead_radar.llm.base import Completion, LLMOutputError, LLMProviderError, TokenPrice

TIMEOUT_S = 120.0
MAX_OUTPUT_TOKENS = 4000


class ClaudeClient:
    def __init__(
        self, api_key: str, model: str, price: TokenPrice, effort: Literal["low", "medium", "high"] = "medium"
    ) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=TIMEOUT_S)
        self._model = model
        self._price = price
        self._effort = effort

    async def complete[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> Completion[T]:
        # Structured outputs rather than a forced tool call: Sonnet 5.5 rejects forced tool_choice with a 400.
        try:
            response = await self._client.messages.parse(
                model=self._model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                output_config={"effort": self._effort},
            )
        except anthropic.APIError as exc:
            raise LLMProviderError(f"anthropic: {type(exc).__name__}: {exc}") from exc
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise LLMOutputError(f"anthropic: no structured output, stop_reason={response.stop_reason}")
        usage = response.usage
        return Completion(
            output=response.parsed_output,
            model=response.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=self._price.cost(usage.input_tokens, usage.output_tokens),
        )
