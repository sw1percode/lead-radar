import json
from collections.abc import AsyncIterator, Callable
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

Handler = Callable[[httpx2.Request], httpx2.Response]


class Fit(BaseModel):
    fit: bool
    reason: str


class Page[T: BaseModel](BaseModel):
    items: list[T]


def fixture_body() -> dict[str, Any]:
    body: dict[str, Any] = json.loads(FIXTURE.read_text())
    return body


@pytest.fixture
async def client_for() -> AsyncIterator[Callable[[Handler], OpenAIClient]]:
    clients: list[httpx2.AsyncClient] = []

    def make(handler: Handler) -> OpenAIClient:
        http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
        clients.append(http)
        return OpenAIClient(http, api_key="sk-test", model="gpt-test", price=PRICE)

    yield make
    for http in clients:
        await http.aclose()


async def complete(client: LLMClient) -> Completion[Fit]:
    return await client.complete(system="You qualify leads.", prompt="Acme hires operators.", schema=Fit)


async def test_returns_validated_output_with_usage_and_cost(
    client_for: Callable[[Handler], OpenAIClient],
) -> None:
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


async def test_generic_schema_name_is_made_valid_for_openai(
    client_for: Callable[[Handler], OpenAIClient],
) -> None:
    names: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        names.append(json.loads(request.content)["response_format"]["json_schema"]["name"])
        return httpx2.Response(200, json=with_choice(message={"content": '{"items": []}'}))

    await client_for(handler).complete(system="s", prompt="p", schema=Page[Fit])

    assert names == ["Page_Fit_"]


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
        (with_choice(finish_reason="content_filter"), "content filter"),
        (with_choice(message={"content": '{"fit": "maybe"}'}), "does not match Fit"),
        ({**fixture_body(), "choices": []}, "no choices"),
    ],
    ids=["refusal", "truncated", "content-filter", "schema-mismatch", "no-choices"],
)
async def test_unusable_answer_raises_output_error(
    client_for: Callable[[Handler], OpenAIClient], body: dict[str, Any], error: str
) -> None:
    client = client_for(lambda _: httpx2.Response(200, json=body))

    with pytest.raises(LLMOutputError, match=error):
        await complete(client)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (
            httpx2.Response(429, json={"error": {"message": "Rate limit reached"}}),
            "HTTP 429: Rate limit reached",
        ),
        (httpx2.Response(502, text="<html>Bad gateway</html>"), "HTTP 502: <html>Bad gateway"),
        (httpx2.Response(200, json={"unexpected": True}), "unexpected response shape"),
    ],
    ids=["json-error", "non-json-error", "malformed-200"],
)
async def test_bad_response_raises_provider_error(
    client_for: Callable[[Handler], OpenAIClient], response: httpx2.Response, error: str
) -> None:
    client = client_for(lambda _: response)

    with pytest.raises(LLMProviderError, match=error):
        await complete(client)


async def test_network_failure_raises_provider_error(client_for: Callable[[Handler], OpenAIClient]) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(LLMProviderError, match="ConnectError"):
        await complete(client_for(handler))


def test_cost_rounds_to_the_cost_column_scale() -> None:
    # 1 * 2.50 / 1M = 0.0000025, which numeric(10, 6) cannot hold.
    assert PRICE.cost(input_tokens=1, output_tokens=0) == Decimal("0.000002")
