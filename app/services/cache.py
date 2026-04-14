from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings


class CacheService:
    def __init__(self) -> None:
        self.client = Redis.from_url(settings.redis_url, decode_responses=True)
        self.ttl = settings.cache_ttl_seconds

    async def get_json(self, key: str) -> Any | None:
        value = await self.client.get(key)
        return json.loads(value) if value else None

    async def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        await self.client.set(key, json.dumps(value, default=str), ex=ttl or self.ttl)
