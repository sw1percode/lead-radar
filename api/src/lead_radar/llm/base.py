"""Provider-neutral LLM interface. Callers depend on LLMClient; each provider adapter implements it."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel

# Matches llm_calls.cost_usd numeric(10, 6).
_COST_QUANTUM = Decimal("0.000001")
_TOKENS_PER_PRICE_UNIT = 1_000_000


class LLMError(Exception):
    pass


class LLMProviderError(LLMError):
    """The provider was unreachable or rejected the request."""


class LLMOutputError(LLMError):
    """The provider answered, but not with a valid instance of the requested schema."""


@dataclass(frozen=True)
class TokenPrice:
    """USD per million tokens, as providers publish it."""

    input_usd: Decimal
    output_usd: Decimal

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        total = input_tokens * self.input_usd + output_tokens * self.output_usd
        return (total / _TOKENS_PER_PRICE_UNIT).quantize(_COST_QUANTUM)


@dataclass(frozen=True)
class Completion[T: BaseModel]:
    """A validated structured answer plus what it cost; the fields map onto an LlmCall row."""

    output: T
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class LLMClient(Protocol):
    async def complete[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> Completion[T]:
        """Answers `prompt` as an instance of `schema`, or raises LLMProviderError / LLMOutputError."""
        ...
