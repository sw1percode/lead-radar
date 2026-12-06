"""OpenAI adapter (LLM_PROVIDER=openai): Chat Completions with a JSON-schema response format."""

import re

import httpx2
from pydantic import BaseModel, ValidationError

from lead_radar.llm.base import Completion, LLMOutputError, LLMProviderError, TokenPrice

API_URL = "https://api.openai.com/v1/chat/completions"
TIMEOUT_S = 60.0
DEFAULT_MAX_OUTPUT_TOKENS = 2048


class _Message(BaseModel):
    content: str | None
    refusal: str | None = None


class _Choice(BaseModel):
    message: _Message
    finish_reason: str


class _Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class _ChatResponse(BaseModel):
    model: str
    choices: list[_Choice]
    usage: _Usage


class _Error(BaseModel):
    message: str


class _ErrorBody(BaseModel):
    error: _Error


class OpenAIClient:
    def __init__(
        self,
        http: httpx2.AsyncClient,
        api_key: str,
        model: str,
        price: TokenPrice,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._model = model
        self._price = price
        self._max_output_tokens = max_output_tokens

    async def complete[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> Completion[T]:
        body = {
            "model": self._model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            # Not strict: strict mode needs additionalProperties=false and every field required, which plain
            # Pydantic schemas do not guarantee. The answer is validated against the schema below instead.
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": _schema_name(schema), "schema": schema.model_json_schema()},
            },
            "max_completion_tokens": self._max_output_tokens,
        }
        response = await self._post(body)
        return self._completion(response, schema)

    async def _post(self, body: dict[str, object]) -> _ChatResponse:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        try:
            response = await self._http.post(API_URL, json=body, headers=headers, timeout=TIMEOUT_S)
        except httpx2.RequestError as exc:
            raise LLMProviderError(f"openai: {type(exc).__name__}") from exc
        if response.is_error:
            raise LLMProviderError(f"openai: HTTP {response.status_code}: {_error_message(response)}")
        try:
            return _ChatResponse.model_validate_json(response.content)
        except ValidationError as exc:
            raise LLMProviderError("openai: unexpected response shape") from exc

    def _completion[T: BaseModel](self, response: _ChatResponse, schema: type[T]) -> Completion[T]:
        if not response.choices:
            raise LLMOutputError("openai: no choices in the response")
        choice = response.choices[0]
        if choice.message.refusal:
            raise LLMOutputError(f"openai refused: {choice.message.refusal}")
        if choice.finish_reason == "length":
            raise LLMOutputError(f"openai: output cut at {self._max_output_tokens} tokens")
        if choice.finish_reason == "content_filter":
            raise LLMOutputError("openai: output blocked by the content filter")
        try:
            output = schema.model_validate_json(choice.message.content or "")
        except ValidationError as exc:
            raise LLMOutputError(f"openai: answer does not match {schema.__name__}") from exc
        usage = response.usage
        return Completion(
            output=output,
            model=response.model,
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            cost_usd=self._price.cost(usage.prompt_tokens, usage.completion_tokens),
        )


def _schema_name(schema: type[BaseModel]) -> str:
    # OpenAI accepts ^[a-zA-Z0-9_-]{1,64}$; a generic model is named like "Page[Lead]".
    return re.sub(r"[^a-zA-Z0-9_-]", "_", schema.__name__)[:64]


def _error_message(response: httpx2.Response) -> str:
    try:
        return _ErrorBody.model_validate_json(response.content).error.message
    except ValidationError:
        return response.text[:200]
