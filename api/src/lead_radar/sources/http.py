import asyncio
import logging
import time
from collections.abc import Sequence

import httpx2

logger = logging.getLogger(__name__)

TIMEOUT_S = 15.0
MAX_ATTEMPTS = 3
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
_MAX_RETRY_AFTER_S = 60.0


class SourceHttpError(Exception):
    pass


def http_client(user_agent: str) -> httpx2.AsyncClient:
    """One client per collect run, shared by all sources so connections are pooled."""
    return httpx2.AsyncClient(headers={"User-Agent": user_agent}, timeout=TIMEOUT_S, follow_redirects=True)


class SourceClient:
    """GET with a per-source minimum interval between requests and retries on 429, 5xx and network errors."""

    def __init__(self, http: httpx2.AsyncClient, min_interval_s: float) -> None:
        self._http = http
        self._min_interval_s = min_interval_s
        self._last_request_at = float("-inf")

    async def get(self, url: str, params: Sequence[tuple[str, str | int]] = ()) -> httpx2.Response:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            await self._throttle()
            try:
                response = await self._http.get(url, params=tuple(params))
            except httpx2.TransportError as exc:
                if attempt == MAX_ATTEMPTS:
                    raise SourceHttpError(f"{url}: {type(exc).__name__}") from exc
                await asyncio.sleep(_backoff_s(attempt))
                continue
            if response.status_code not in _RETRYABLE_STATUS or attempt == MAX_ATTEMPTS:
                break
            logger.info("%s returned %s, retrying (attempt %d)", url, response.status_code, attempt)
            await asyncio.sleep(_retry_after_s(response) or _backoff_s(attempt))
        if response.is_error:
            raise SourceHttpError(f"{url}: HTTP {response.status_code}")
        return response

    async def _throttle(self) -> None:
        wait_s = self._last_request_at + self._min_interval_s - time.monotonic()
        if wait_s > 0:
            await asyncio.sleep(wait_s)
        self._last_request_at = time.monotonic()


def _backoff_s(attempt: int) -> float:
    return float(2**attempt)


def _retry_after_s(response: httpx2.Response) -> float | None:
    # Only the delay-seconds form; an HTTP-date falls back to exponential backoff.
    value = response.headers.get("Retry-After", "")
    return min(float(value), _MAX_RETRY_AFTER_S) if value.isdigit() else None
