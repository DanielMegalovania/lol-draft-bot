from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Match, Participant, Player


class StorageService:
    async def upsert_player(self, db: AsyncSession, payload: dict, platform: str, region: str) -> Player:
        puuid = payload["puuid"]
        player = await db.get(Player, puuid)
        if player is None:
            player = Player(
                puuid=puuid,
                game_name=payload.get("game_name") or "",
                tag_line=payload.get("tag_line") or "",
                summoner_id=payload.get("summoner_id"),
                summoner_level=payload.get("summoner_level"),
                platform=platform,
                region=region,
            )
            db.add(player)
        else:
            player.game_name = payload.get("game_name") or player.game_name
            player.tag_line = payload.get("tag_line") or player.tag_line
            player.summoner_id = payload.get("summoner_id") or player.summoner_id
            player.summoner_level = payload.get("summoner_level") or player.summoner_level
            player.platform = platform
            player.region = region
        await db.flush()
        return player

    async def match_exists(self, db: AsyncSession, match_id: str) -> bool:
        return await db.get(Match, match_id) is not None

    async def save_match_payload(self, db: AsyncSession, match_payload: dict) -> None:
        metadata = match_payload.get("metadata", {})
        info = match_payload.get("info", {})
        match_id = metadata.get("matchId")
        if not match_id:
            return

        if await self.match_exists(db, match_id):
            return

        participants = info.get("participants", [])
        teams = info.get("teams", [])
        winning_team_id = None
        for team in teams:
            if team.get("win"):
                winning_team_id = team.get("teamId")
                break

        game_creation_ms = info.get("gameCreation")
        game_creation = None
        if game_creation_ms:
            game_creation = datetime.fromtimestamp(game_creation_ms / 1000, tz=timezone.utc).replace(tzinfo=None)

        match = Match(
            match_id=match_id,
            platform=(info.get("platformId") or "").lower(),
            queue_id=info.get("queueId"),
            game_version=info.get("gameVersion"),
            game_creation=game_creation,
            game_duration=info.get("gameDuration"),
            winning_team_id=winning_team_id,
        )
        db.add(match)
        await db.flush()

        for part in participants:
            puuid = part.get("puuid")
            player = await db.get(Player, puuid)
            if player is None:
                player = Player(
                    puuid=puuid,
                    game_name=part.get("riotIdGameName") or "unknown",
                    tag_line=part.get("riotIdTagline") or "unknown",
                    summoner_id=None,
                    summoner_level=None,
                    platform=(info.get("platformId") or "").lower(),
                    region="",
                )
                db.add(player)
                await db.flush()

            participant = Participant(
                match_id=match_id,
                puuid=puuid,
                champion_name=part.get("championName") or "Unknown",
                champion_id=part.get("championId"),
                team_id=part.get("teamId"),
                win=bool(part.get("win", False)),
                kills=part.get("kills", 0),
                deaths=part.get("deaths", 0),
                assists=part.get("assists", 0),
                total_minions_killed=part.get("totalMinionsKilled", 0),
                neutral_minions_killed=part.get("neutralMinionsKilled", 0),
                gold_earned=part.get("goldEarned", 0),
                total_damage_dealt_to_champions=part.get("totalDamageDealtToChampions", 0),
                vision_score=part.get("visionScore", 0),
                turret_kills=part.get("turretKills", 0),
                dragon_kills=part.get("dragonKills", 0),
                baron_kills=part.get("baronKills", 0),
                damage_per_minute=part.get("challenges", {}).get("damagePerMinute"),
                kill_participation=part.get("challenges", {}).get("killParticipation"),
            )
            db.add(participant)

        await db.commit()
