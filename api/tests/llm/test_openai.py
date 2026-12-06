import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx2
import pytest
from pydantic import BaseModel

from lead_radar.llm.base import Completion, LLMClient, LLMOutputError, LLMProviderError, TokenPrice
from lead_radar.llm.openai import API_URL, OpenAIClient

FIXTURE = Path(__file__).parent.parent / "fixtures" / "openai" / "chat_completion.json"
PRICE = TokenPrice(input_usd=Decimal("2.50"), output_usd=Decimal("10.00"))


class Fit(BaseModel):
    fit: bool
    reason: str


def fixture_body() -> dict[str, Any]:
    body: dict[str, Any] = json.loads(FIXTURE.read_text())
    return body


def client_for(handler: Callable[[httpx2.Request], httpx2.Response]) -> OpenAIClient:
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return OpenAIClient(http, api_key="sk-test", model="gpt-test", price=PRICE)


async def complete(client: LLMClient) -> Completion[Fit]:
    return await client.complete(system="You qualify leads.", prompt="Acme hires operators.", schema=Fit)


async def test_returns_validated_output_with_usage_and_cost() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=fixture_body())

    result = await complete(client_for(handler))

    assert result.output == Fit(fit=True, reason="Hires three order-processing operators")
    assert result.model == "gpt-test-2026-11-01"
    assert (result.input_tokens, result.output_tokens) == (1200, 300)
    # 1200 * 2.50 / 1M + 300 * 10.00 / 1M
    assert result.cost_usd == Decimal("0.006000")

    (request,) = requests
    assert str(request.url) == API_URL
    assert request.headers["Authorization"] == "Bearer sk-test"
    sent = json.loads(request.content)
    assert sent["model"] == "gpt-test"
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]
    assert sent["response_format"]["json_schema"] == {"name": "Fit", "schema": Fit.model_json_schema()}


def with_choice(**changes: Any) -> dict[str, Any]:
    body = fixture_body()
    choice = body["choices"][0]
    choice["message"].update(changes.pop("message", {}))
    choice.update(changes)
    return body


@pytest.mark.parametrize(
    ("body", "error"),
    [
        (with_choice(message={"content": None, "refusal": "I can't help with that."}), "refused"),
        (with_choice(finish_reason="length"), "cut at"),
        (with_choice(message={"content": '{"fit": "maybe"}'}), "does not match Fit"),
        ({**fixture_body(), "choices": []}, "no choices"),
    ],
    ids=["refusal", "truncated", "schema-mismatch", "no-choices"],
)
async def test_unusable_answer_raises_output_error(body: dict[str, Any], error: str) -> None:
    client = client_for(lambda _: httpx2.Response(200, json=body))

    with pytest.raises(LLMOutputError, match=error):
        await complete(client)


async def test_http_error_raises_provider_error_with_openai_message() -> None:
    body = {"error": {"message": "Rate limit reached", "type": "requests"}}
    client = client_for(lambda _: httpx2.Response(429, json=body))

    with pytest.raises(LLMProviderError, match="HTTP 429: Rate limit reached"):
        await complete(client)


async def test_network_failure_raises_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(LLMProviderError, match="ConnectError"):
        await complete(client_for(handler))
