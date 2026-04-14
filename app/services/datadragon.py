from __future__ import annotations

from app.core.config import settings
from app.services.http_client import ResilientHTTPClient


class DataDragonService:
    BASE_URL = "https://ddragon.leagueoflegends.com"

    def __init__(self) -> None:
        self.timeout = settings.riot_timeout
        self.http = ResilientHTTPClient(timeout=self.timeout)

    async def get_versions(self) -> list[str]:
        return await self.http.get_json(f"{self.BASE_URL}/api/versions.json")

    async def get_champion_list(self, locale: str = "en_US") -> dict:
        version = settings.data_dragon_version
        if version == "latest":
            version = (await self.get_versions())[0]
        return await self.http.get_json(f"{self.BASE_URL}/cdn/{version}/data/{locale}/champion.json")
