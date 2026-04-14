from __future__ import annotations

from typing import Any

import httpx

from app.core.logging import get_logger
from app.utils.retry import async_retry

logger = get_logger("app.http")


class ResilientHTTPClient:
    def __init__(self, *, timeout: int, headers: dict[str, str] | None = None, follow_redirects: bool = True) -> None:
        self.timeout = timeout
        self.headers = headers or {}
        self.follow_redirects = follow_redirects

    async def get_json(self, url: str, *, params: dict[str, Any] | None = None) -> Any:
        async def runner() -> Any:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers, follow_redirects=self.follow_redirects) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.json()

        logger.debug("GET JSON %s", url)
        return await async_retry(runner)

    async def get_text(self, url: str, *, params: dict[str, Any] | None = None) -> str:
        async def runner() -> str:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers, follow_redirects=self.follow_redirects) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.text

        logger.debug("GET TEXT %s", url)
        return await async_retry(runner)
