from __future__ import annotations

from sqlalchemy import Integer, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Match, Participant, Player


class PlayerStatsService:
    async def get_player_champion_stats(
        self,
        db: AsyncSession,
        puuid: str,
        champion_name: str,
        last_n: int = 20,
        queue_id: int | None = None,
    ) -> dict:
        subquery = (
            select(Participant.id)
            .join(Match, Match.match_id == Participant.match_id)
            .where(Participant.puuid == puuid, func.lower(Participant.champion_name) == champion_name.lower())
            .order_by(desc(Match.game_creation))
            .limit(last_n)
        )
        if queue_id is not None:
            subquery = subquery.where(Match.queue_id == queue_id)

        subquery = subquery.subquery()

        query = (
            select(
                func.count(Participant.id).label("games"),
                func.avg(func.cast(Participant.win, Integer)).label("win_rate"),
                func.avg(Participant.kills).label("avg_kills"),
                func.avg(Participant.deaths).label("avg_deaths"),
                func.avg(Participant.assists).label("avg_assists"),
                func.avg(Participant.vision_score).label("avg_vision_score"),
                func.avg(Participant.damage_per_minute).label("avg_damage_per_minute"),
                func.avg(Participant.kill_participation).label("avg_kill_participation"),
            )
            .where(Participant.id.in_(select(subquery.c.id)))
        )

        row = (await db.execute(query)).one()
        games = int(row.games or 0)
        return {
            "games": games,
            "win_rate": float(row.win_rate or 0.0),
            "avg_kills": float(row.avg_kills or 0.0),
            "avg_deaths": float(row.avg_deaths or 0.0),
            "avg_assists": float(row.avg_assists or 0.0),
            "avg_vision_score": float(row.avg_vision_score or 0.0),
            "avg_damage_per_minute": float(row.avg_damage_per_minute or 0.0),
            "avg_kill_participation": float(row.avg_kill_participation or 0.0),
            "sample_size_ok": games >= min(10, last_n),
        }

    async def resolve_player_by_riot_id(self, db: AsyncSession, game_name: str, tag_line: str) -> Player | None:
        query = select(Player).where(Player.game_name == game_name, Player.tag_line == tag_line)
        return (await db.execute(query)).scalar_one_or_none()
