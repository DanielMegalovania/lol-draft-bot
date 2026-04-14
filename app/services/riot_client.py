from __future__ import annotations

import asyncio
from typing import Any

from app.core.config import settings
from app.services.http_client import ResilientHTTPClient


class RiotAPIClient:
    def __init__(self) -> None:
        self.api_key = settings.riot_api_key
        self.platform = settings.riot_platform
        self.region = settings.riot_region
        self.timeout = settings.riot_timeout
        self.platform_base = f"https://{self.platform}.api.riotgames.com"
        self.region_base = f"https://{self.region}.api.riotgames.com"
        self.http = ResilientHTTPClient(timeout=self.timeout, headers={"X-Riot-Token": self.api_key})

    async def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return await self.http.get_json(url, params=params)

    async def get_account_by_riot_id(self, game_name: str, tag_line: str) -> dict:
        url = f"{self.region_base}/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
        return await self._get(url)

    async def get_summoner_by_puuid(self, puuid: str) -> dict:
        url = f"{self.platform_base}/lol/summoner/v4/summoners/by-puuid/{puuid}"
        return await self._get(url)

    async def get_ranked_entries_by_summoner(self, summoner_id: str) -> list[dict]:
        url = f"{self.platform_base}/lol/league/v4/entries/by-summoner/{summoner_id}"
        return await self._get(url)

    async def get_top_masteries_by_puuid(self, puuid: str, count: int = 5) -> list[dict]:
        url = f"{self.platform_base}/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}/top"
        return await self._get(url, params={"count": count})

    async def get_match_ids_by_puuid(self, puuid: str, start: int = 0, count: int = 20, queue: int | None = None) -> list[str]:
        url = f"{self.region_base}/lol/match/v5/matches/by-puuid/{puuid}/ids"
        params: dict[str, Any] = {"start": start, "count": count}
        if queue is not None:
            params["queue"] = queue
        return await self.http.get_json(url, params=params)

    async def get_match(self, match_id: str) -> dict:
        url = f"{self.region_base}/lol/match/v5/matches/{match_id}"
        return await self._get(url)

    async def get_matches_bulk(self, match_ids: list[str], concurrency: int = 4) -> list[dict]:
        semaphore = asyncio.Semaphore(concurrency)

        async def worker(match_id: str) -> dict:
            async with semaphore:
                return await self.get_match(match_id)

        return await asyncio.gather(*(worker(mid) for mid in match_ids))

    async def get_player_summary(self, game_name: str, tag_line: str) -> dict:
        account = await self.get_account_by_riot_id(game_name, tag_line)
        puuid = account["puuid"]
        summoner = await self.get_summoner_by_puuid(puuid)
        ranked = await self.get_ranked_entries_by_summoner(summoner["id"])
        masteries = await self.get_top_masteries_by_puuid(puuid, count=5)
        recent_match_ids = await self.get_match_ids_by_puuid(puuid, count=10)
        return {
            "game_name": game_name,
            "tag_line": tag_line,
            "puuid": puuid,
            "summoner_level": summoner.get("summonerLevel"),
            "ranked_entries": ranked,
            "top_masteries": masteries,
            "recent_match_ids": recent_match_ids,
        }
