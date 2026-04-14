from __future__ import annotations

from typing import Any

from app.core.config import settings
from app.services.http_client import ResilientHTTPClient
from app.utils.normalization import normalize_team_name


class LeaguepediaClient:
    def __init__(self) -> None:
        self.base_url = settings.leaguepedia_base_url.rstrip("/")
        self.api_url = f"{self.base_url}/api.php"
        self.timeout = settings.leaguepedia_timeout
        self.http = ResilientHTTPClient(timeout=self.timeout)

    async def _request(self, params: dict[str, Any]) -> dict[str, Any]:
        data = await self.http.get_json(self.api_url, params=params)
        if "error" in data:
            raise RuntimeError(str(data["error"]))
        return data

    async def cargo_query(self, *, tables: str, fields: str, where: str | None = None, join_on: str | None = None, group_by: str | None = None, order_by: str | None = None, limit: int = 10, offset: int = 0) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "action": "cargoquery",
            "format": "json",
            "tables": tables,
            "fields": fields,
            "limit": limit,
            "offset": offset,
        }
        if where:
            params["where"] = where
        if join_on:
            params["join_on"] = join_on
        if group_by:
            params["group_by"] = group_by
        if order_by:
            params["order_by"] = order_by

        payload = await self._request(params)
        return [row.get("title", {}) for row in payload.get("cargoquery", [])]

    async def upcoming_matches(self, limit: int = 10) -> list[dict[str, Any]]:
        fields = ", ".join([
            "MatchSchedule.OverviewPage=overview_page",
            "MatchSchedule.Team1=team1",
            "MatchSchedule.Team2=team2",
            "MatchSchedule.BestOf=best_of",
            "MatchSchedule.DateTime_UTC=date_utc",
            "MatchSchedule.Tab=tab",
            "MatchSchedule.NPage=npage",
            "Tournaments.Name=tournament_name",
            "Tournaments.League=league",
            "Tournaments.Region=region",
        ])
        return await self.cargo_query(
            tables="MatchSchedule,Tournaments",
            fields=fields,
            join_on="MatchSchedule.OverviewPage=Tournaments.OverviewPage",
            where="MatchSchedule.DateTime_UTC >= NOW()",
            order_by="MatchSchedule.DateTime_UTC ASC",
            limit=limit,
        )

    async def recent_team_games(self, team_name: str, limit: int = 10) -> list[dict[str, Any]]:
        normalized_team = normalize_team_name(team_name)
        safe_team = normalized_team.replace("'", "\\'")
        fields = ", ".join([
            "ScoreboardGames._pageName=page_name",
            "ScoreboardGames.OverviewPage=overview_page",
            "ScoreboardGames.Team1=team1",
            "ScoreboardGames.Team2=team2",
            "ScoreboardGames.WinTeam=win_team",
            "ScoreboardGames.DateTime_UTC=date_utc",
            "ScoreboardGames.Gamelength_Number=game_length_minutes",
            "ScoreboardTeams.Team=team",
            "ScoreboardTeams.Side=side",
            "ScoreboardTeams.IsWinner=is_winner",
            "ScoreboardTeams.Kills=kills",
            "ScoreboardTeams.Towers=towers",
            "ScoreboardTeams.Dragons=dragons",
            "ScoreboardTeams.RiftHeralds=rift_heralds",
            "ScoreboardTeams.VoidGrubs=void_grubs",
            "ScoreboardTeams.Barons=barons",
            "ScoreboardTeams.Atakhans=atakhans",
            "ScoreboardTeams.Gold=gold",
            "Tournaments.Name=tournament_name",
            "Tournaments.Region=region",
            "Tournaments.League=league",
        ])
        where = f"ScoreboardTeams.Team='{safe_team}' AND ScoreboardGames.DateTime_UTC IS NOT NULL"
        return await self.cargo_query(
            tables="ScoreboardGames,ScoreboardTeams,Tournaments",
            fields=fields,
            join_on=",".join([
                "ScoreboardGames._pageName=ScoreboardTeams._pageName",
                "ScoreboardGames.OverviewPage=Tournaments.OverviewPage",
            ]),
            where=where,
            order_by="ScoreboardGames.DateTime_UTC DESC",
            limit=limit,
        )

    async def scoreboard_team_rows_for_pages(self, page_names: list[str]) -> list[dict[str, Any]]:
        if not page_names:
            return []
        escaped = [name.replace("'", "\\'") for name in page_names]
        where = " OR ".join([f"ScoreboardTeams._pageName='{name}'" for name in escaped])
        fields = ", ".join([
            "ScoreboardTeams._pageName=page_name",
            "ScoreboardTeams.Team=team",
            "ScoreboardTeams.Side=side",
            "ScoreboardTeams.IsWinner=is_winner",
            "ScoreboardTeams.Kills=kills",
            "ScoreboardTeams.Towers=towers",
            "ScoreboardTeams.Dragons=dragons",
            "ScoreboardTeams.RiftHeralds=rift_heralds",
            "ScoreboardTeams.VoidGrubs=void_grubs",
            "ScoreboardTeams.Barons=barons",
            "ScoreboardTeams.Atakhans=atakhans",
            "ScoreboardTeams.Gold=gold",
        ])
        return await self.cargo_query(tables="ScoreboardTeams", fields=fields, where=where, limit=max(20, len(page_names) * 2))


    async def scoreboard_games_for_overview(self, overview_page: str, limit: int = 10) -> list[dict[str, Any]]:
        safe_page = overview_page.replace("'", "\\'")
        fields = ", ".join([
            "ScoreboardGames._pageName=page_name",
            "ScoreboardGames.OverviewPage=overview_page",
            "ScoreboardGames.Team1=team1",
            "ScoreboardGames.Team2=team2",
            "ScoreboardGames.Team1Picks=team1_picks_raw",
            "ScoreboardGames.Team2Picks=team2_picks_raw",
            "ScoreboardGames.DateTime_UTC=date_utc",
            "ScoreboardGames.WinTeam=win_team",
            "ScoreboardGames.N_GameInMatch=game_number",
            "ScoreboardGames.MatchHistory=match_history",
            "Tournaments.Name=tournament_name",
            "Tournaments.League=league",
            "Tournaments.Region=region",
            "MatchSchedule.BestOf=best_of",
        ])
        return await self.cargo_query(
            tables="ScoreboardGames,Tournaments,MatchSchedule",
            fields=fields,
            join_on=",".join([
                "ScoreboardGames.OverviewPage=Tournaments.OverviewPage",
                "ScoreboardGames.OverviewPage=MatchSchedule.OverviewPage",
            ]),
            where=f"ScoreboardGames.OverviewPage='{safe_page}'",
            order_by="ScoreboardGames.DateTime_UTC DESC",
            limit=limit,
        )

    async def scoreboard_players_for_page(self, page_name: str) -> list[dict[str, Any]]:
        safe_page = page_name.replace("'", "\\'")
        fields = ", ".join([
            "ScoreboardPlayers._pageName=page_name",
            "ScoreboardPlayers.Team=team",
            "ScoreboardPlayers.Link=player_name",
            "ScoreboardPlayers.IngameRole=role",
            "ScoreboardPlayers.Champion=champion",
            "ScoreboardPlayers.Kills=kills",
            "ScoreboardPlayers.Deaths=deaths",
            "ScoreboardPlayers.Assists=assists",
        ])
        return await self.cargo_query(
            tables="ScoreboardPlayers",
            fields=fields,
            where=f"ScoreboardPlayers._pageName='{safe_page}'",
            limit=10,
        )

    async def scoreboard_game_details(self, page_name: str) -> dict[str, Any] | None:
        safe_page = page_name.replace("'", "\\'")
        fields = ", ".join([
            "ScoreboardGames._pageName=page_name",
            "ScoreboardGames.OverviewPage=overview_page",
            "ScoreboardGames.Team1=team1",
            "ScoreboardGames.Team2=team2",
            "ScoreboardGames.Team1Picks=team1_picks_raw",
            "ScoreboardGames.Team2Picks=team2_picks_raw",
            "ScoreboardGames.DateTime_UTC=date_utc",
            "ScoreboardGames.WinTeam=win_team",
            "ScoreboardGames.N_GameInMatch=game_number",
            "Tournaments.Name=tournament_name",
            "Tournaments.League=league",
            "Tournaments.Region=region",
            "MatchSchedule.BestOf=best_of",
        ])
        rows = await self.cargo_query(
            tables="ScoreboardGames,Tournaments,MatchSchedule",
            fields=fields,
            join_on=",".join([
                "ScoreboardGames.OverviewPage=Tournaments.OverviewPage",
                "ScoreboardGames.OverviewPage=MatchSchedule.OverviewPage",
            ]),
            where=f"ScoreboardGames._pageName='{safe_page}'",
            limit=1,
        )
        if not rows:
            return None
        row = rows[0]
        players = await self.scoreboard_players_for_page(page_name)
        row["team1_picks"] = self._split_picks(row.get("team1_picks_raw"))
        row["team2_picks"] = self._split_picks(row.get("team2_picks_raw"))
        row["team1_players"] = [p for p in players if normalize_team_name(str(p.get("team") or "")) == normalize_team_name(str(row.get("team1") or ""))]
        row["team2_players"] = [p for p in players if normalize_team_name(str(p.get("team") or "")) == normalize_team_name(str(row.get("team2") or ""))]
        return row

    @staticmethod
    def _split_picks(raw: Any) -> list[str]:
        if raw is None:
            return []
        text = str(raw).replace(";", ",").strip()
        return [item.strip() for item in text.split(",") if item.strip()]

    async def game_draft(self, overview_page: str, limit: int = 5) -> list[dict[str, Any]]:
        safe_page = overview_page.replace("'", "\\'")
        fields = ", ".join([
            "PicksAndBansS7.Team1Ban1=team1_ban1",
            "PicksAndBansS7.Team1Ban2=team1_ban2",
            "PicksAndBansS7.Team1Ban3=team1_ban3",
            "PicksAndBansS7.Team1Ban4=team1_ban4",
            "PicksAndBansS7.Team1Ban5=team1_ban5",
            "PicksAndBansS7.Team2Ban1=team2_ban1",
            "PicksAndBansS7.Team2Ban2=team2_ban2",
            "PicksAndBansS7.Team2Ban3=team2_ban3",
            "PicksAndBansS7.Team2Ban4=team2_ban4",
            "PicksAndBansS7.Team2Ban5=team2_ban5",
            "PicksAndBansS7.Team1Role1=team1_role1",
            "PicksAndBansS7.Team1Role2=team1_role2",
            "PicksAndBansS7.Team1Role3=team1_role3",
            "PicksAndBansS7.Team1Role4=team1_role4",
            "PicksAndBansS7.Team1Role5=team1_role5",
            "PicksAndBansS7.Team2Role1=team2_role1",
            "PicksAndBansS7.Team2Role2=team2_role2",
            "PicksAndBansS7.Team2Role3=team2_role3",
            "PicksAndBansS7.Team2Role4=team2_role4",
            "PicksAndBansS7.Team2Role5=team2_role5",
            "ScoreboardGames.Team1=team1",
            "ScoreboardGames.Team2=team2",
            "ScoreboardGames.Team1Picks=team1_picks",
            "ScoreboardGames.Team2Picks=team2_picks",
            "ScoreboardGames.DateTime_UTC=date_utc",
            "ScoreboardGames.WinTeam=win_team",
            "Tournaments.Name=tournament_name",
        ])
        return await self.cargo_query(
            tables="PicksAndBansS7,ScoreboardGames,Tournaments",
            fields=fields,
            join_on=",".join([
                "PicksAndBansS7.GameId=ScoreboardGames.GameId",
                "ScoreboardGames.OverviewPage=Tournaments.OverviewPage",
            ]),
            where=f"ScoreboardGames.OverviewPage='{safe_page}'",
            order_by="ScoreboardGames.DateTime_UTC DESC",
            limit=limit,
        )
