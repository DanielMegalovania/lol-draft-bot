from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

import httpx

from app.core.config import settings

T = TypeVar("T")


async def async_retry(func: Callable[[], Awaitable[T]], *, retries: int | None = None, base_delay_ms: int | None = None) -> T:
    retries = retries if retries is not None else settings.http_max_retries
    base_delay_ms = base_delay_ms if base_delay_ms is not None else settings.http_retry_base_delay_ms

    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            return await func()
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            retryable = True
            if isinstance(exc, httpx.HTTPStatusError):
                status = exc.response.status_code
                retryable = status in {408, 409, 425, 429, 500, 502, 503, 504}
            if not retryable or attempt >= retries:
                raise
            last_exc = exc
            retry_after = None
            if isinstance(exc, httpx.HTTPStatusError):
                retry_after = exc.response.headers.get("Retry-After")
            delay = float(retry_after) if retry_after else (base_delay_ms / 1000) * (2 ** attempt)
            await asyncio.sleep(delay)
    if last_exc:
        raise last_exc
    raise RuntimeError("Retry helper falhou sem exceção conhecida.")
