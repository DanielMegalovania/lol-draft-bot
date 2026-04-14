from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.riot_client import RiotAPIClient
from app.services.storage import StorageService


class IngestionService:
    def __init__(self) -> None:
        self.riot = RiotAPIClient()
        self.storage = StorageService()

    async def ingest_recent_matches(
        self,
        db: AsyncSession,
        game_name: str,
        tag_line: str,
        count: int | None = None,
        queue: int | None = None,
    ) -> dict:
        count = count or settings.default_match_count

        account = await self.riot.get_account_by_riot_id(game_name, tag_line)
        puuid = account["puuid"]
        summoner = await self.riot.get_summoner_by_puuid(puuid)

        await self.storage.upsert_player(
            db,
            {
                "puuid": puuid,
                "game_name": game_name,
                "tag_line": tag_line,
                "summoner_id": summoner.get("id"),
                "summoner_level": summoner.get("summonerLevel"),
            },
            platform=settings.riot_platform,
            region=settings.riot_region,
        )
        await db.commit()

        match_ids = await self.riot.get_match_ids_by_puuid(puuid, count=count, queue=queue)
        match_payloads = await self.riot.get_matches_bulk(match_ids)

        saved = 0
        for payload in match_payloads:
            exists_before = await self.storage.match_exists(db, payload.get("metadata", {}).get("matchId", ""))
            await self.storage.save_match_payload(db, payload)
            if not exists_before:
                saved += 1

        return {
            "game_name": game_name,
            "tag_line": tag_line,
            "puuid": puuid,
            "requested_matches": len(match_ids),
            "new_matches_saved": saved,
            "match_ids": match_ids,
        }
