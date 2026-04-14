from __future__ import annotations

from app.models.schemas import TeamRecentStats
from app.services.leaguepedia_client import LeaguepediaClient


class LeaguepediaStatsService:
    def __init__(self) -> None:
        self.client = LeaguepediaClient()

    async def get_team_recent_stats(self, team_name: str, limit: int = 10) -> dict:
        rows = await self.client.recent_team_games(team_name=team_name, limit=limit)
        if not rows:
            return {
                "team_name": team_name,
                "games_sample": 0,
                "avg_kills": 0.0,
                "avg_deaths": 0.0,
                "avg_towers": 0.0,
                "avg_dragons": 0.0,
                "avg_heralds": 0.0,
                "avg_barons": 0.0,
                "first_blood_rate": 0.0,
                "first_tower_rate": 0.0,
                "win_rate_recent": 0.0,
                "avg_void_grubs": 0.0,
                "avg_atakhans": 0.0,
                "source": "leaguepedia",
                "raw_games": [],
            }

        sample = len(rows)
        page_names = [str(r.get("page_name") or "") for r in rows if r.get("page_name")]
        all_team_rows = await self.client.scoreboard_team_rows_for_pages(page_names)
        rows_by_page: dict[str, list[dict]] = {}
        for row in all_team_rows:
            rows_by_page.setdefault(str(row.get("page_name") or ""), []).append(row)

        total_kills = sum(float(r.get("kills") or 0) for r in rows)
        total_towers = sum(float(r.get("towers") or 0) for r in rows)
        total_dragons = sum(float(r.get("dragons") or 0) for r in rows)
        total_heralds = sum(float(r.get("rift_heralds") or 0) for r in rows)
        total_barons = sum(float(r.get("barons") or 0) for r in rows)
        total_void_grubs = sum(float(r.get("void_grubs") or 0) for r in rows)
        total_atakhans = sum(float(r.get("atakhans") or 0) for r in rows)
        wins = sum(1 for r in rows if self._is_truthy(r.get("is_winner")))

        enemy_kills = 0.0
        for row in rows:
            page_name = str(row.get("page_name") or "")
            current_team = (row.get("team") or "").strip().lower()
            peers = rows_by_page.get(page_name, [])
            for peer in peers:
                peer_team = (peer.get("team") or "").strip().lower()
                if peer_team and peer_team != current_team:
                    enemy_kills += float(peer.get("kills") or 0)
                    break

        return {
            "team_name": team_name,
            "games_sample": sample,
            "avg_kills": round(total_kills / sample, 2),
            "avg_deaths": round(enemy_kills / sample, 2),
            "avg_towers": round(total_towers / sample, 2),
            "avg_dragons": round(total_dragons / sample, 2),
            "avg_heralds": round(total_heralds / sample, 2),
            "avg_barons": round(total_barons / sample, 2),
            "first_blood_rate": 0.0,
            "first_tower_rate": 0.0,
            "win_rate_recent": round(wins / sample, 4),
            "avg_void_grubs": round(total_void_grubs / sample, 2),
            "avg_atakhans": round(total_atakhans / sample, 2),
            "source": "leaguepedia",
            "raw_games": rows,
        }

    @staticmethod
    def _is_truthy(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        return str(value).strip().lower() in {"1", "true", "yes"}
