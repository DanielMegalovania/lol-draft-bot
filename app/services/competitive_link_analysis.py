from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from app.models.schemas import AnalyzeResponse, DraftInput, PlayerChampionStats, TeamRecentStats
from app.services.analyzer import DraftAnalyzerService
from app.services.leaguepedia_client import LeaguepediaClient
from app.services.leaguepedia_stats import LeaguepediaStatsService
from app.utils.normalization import normalize_champion_name, normalize_team_name


@dataclass
class ParsedLeaguepediaLink:
    source: str
    url: str
    overview_page: str | None = None
    page_name: str | None = None
    game_number: int | None = None


class CompetitiveLinkAnalysisService:
    def __init__(self) -> None:
        self.leaguepedia = LeaguepediaClient()
        self.leaguepedia_stats = LeaguepediaStatsService()
        self.analyzer = DraftAnalyzerService()

    async def analyze_from_link(self, url: str, recent_games: int = 8, game_number: int | None = None) -> dict[str, Any]:
        parsed = self.parse_competitive_link(url)
        inferred_game_number = game_number or parsed.game_number

        if parsed.source != "leaguepedia":
            raise ValueError("No momento a V4.2 aceita links do Leaguepedia/LoL Fandom para análise automática.")

        if parsed.page_name:
            scoreboard = await self.leaguepedia.scoreboard_game_details(page_name=parsed.page_name)
            if not scoreboard:
                raise ValueError("Não consegui resolver os dados da partida a partir do page_name do link.")
            overview_page = scoreboard.get("overview_page")
            game_payload = scoreboard
        else:
            overview_page = parsed.overview_page
            if not overview_page:
                raise ValueError("Não consegui extrair o overview_page do link informado.")
            game_payload = await self._resolve_game_from_overview_page(overview_page, inferred_game_number)

        blue_name = normalize_team_name(str(game_payload.get("team1") or "Blue Team"))
        red_name = normalize_team_name(str(game_payload.get("team2") or "Red Team"))
        blue_champions = [normalize_champion_name(c) for c in game_payload.get("team1_picks", []) if c]
        red_champions = [normalize_champion_name(c) for c in game_payload.get("team2_picks", []) if c]

        if len(blue_champions) != 5 or len(red_champions) != 5:
            raise ValueError("Não foi possível identificar os 10 picks completos a partir do link.")

        blue_player_stats = self._build_placeholder_player_stats(game_payload.get("team1_players", []), blue_champions, blue_name)
        red_player_stats = self._build_placeholder_player_stats(game_payload.get("team2_players", []), red_champions, red_name)

        blue_recent = TeamRecentStats(**(await self.leaguepedia_stats.get_team_recent_stats(blue_name, limit=recent_games)).model_dump(exclude={"source", "raw_games"}))
        red_recent = TeamRecentStats(**(await self.leaguepedia_stats.get_team_recent_stats(red_name, limit=recent_games)).model_dump(exclude={"source", "raw_games"}))

        result: AnalyzeResponse = self.analyzer.analyze(
            DraftInput(side="blue", team_name=blue_name, champions=blue_champions, player_stats=blue_player_stats, team_recent=blue_recent),
            DraftInput(side="red", team_name=red_name, champions=red_champions, player_stats=red_player_stats, team_recent=red_recent),
            mode="competitive",
        )

        return {
            "source": "leaguepedia_link",
            "analysis_mode": "competitive",
            "resolved": {
                "url": url,
                "overview_page": overview_page,
                "page_name": game_payload.get("page_name"),
                "tournament_name": game_payload.get("tournament_name"),
                "date_utc": game_payload.get("date_utc"),
                "best_of": game_payload.get("best_of"),
                "game_number": game_payload.get("game_number"),
            },
            "blue_team_name": blue_name,
            "red_team_name": red_name,
            "blue_champions": blue_champions,
            "red_champions": red_champions,
            "blue_player_stats": [p.model_dump() for p in blue_player_stats],
            "red_player_stats": [p.model_dump() for p in red_player_stats],
            "blue_team_recent": blue_recent.model_dump(),
            "red_team_recent": red_recent.model_dump(),
            "result": result.model_dump(),
            "debug": {
                "team1_players_found": len(game_payload.get("team1_players", [])),
                "team2_players_found": len(game_payload.get("team2_players", [])),
                "link_source": parsed.source,
            },
        }

    def parse_competitive_link(self, url: str) -> ParsedLeaguepediaLink:
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower()
        path = unquote(parsed.path or "")
        query = parse_qs(parsed.query)

        if "lol.fandom.com" in host or "leagueoflegends.fandom.com" in host:
            page_name = None
            overview_page = None
            game_number = None

            # /wiki/LCK/2026_Season/Round_1/Match_1
            if "/wiki/" in path:
                page_name = path.split("/wiki/", 1)[1].strip("/") or None
                overview_page = page_name

            # ?game=2 or ?match=...
            for key in ("game", "game_number", "map"):
                if key in query:
                    try:
                        game_number = int(query[key][0])
                        break
                    except Exception:
                        pass

            # oldid or cargo URLs won't always help, but page_name still may be enough
            return ParsedLeaguepediaLink(source="leaguepedia", url=url, overview_page=overview_page, page_name=page_name, game_number=game_number)

        raise ValueError("Link não suportado. Use um link do Leaguepedia/LoL Fandom.")

    async def _resolve_game_from_overview_page(self, overview_page: str, game_number: int | None) -> dict[str, Any]:
        games = await self.leaguepedia.scoreboard_games_for_overview(overview_page=overview_page, limit=10)
        if not games:
            raise ValueError("Não encontrei jogos para o overview_page informado.")

        chosen: dict[str, Any] | None = None
        if game_number is not None:
            for row in games:
                if int(row.get("game_number") or 0) == int(game_number):
                    chosen = row
                    break
        if chosen is None:
            chosen = games[0]

        page_name = chosen.get("page_name")
        if not page_name:
            raise ValueError("Não consegui resolver o page_name do jogo escolhido.")
        details = await self.leaguepedia.scoreboard_game_details(page_name=page_name)
        if not details:
            raise ValueError("Não consegui carregar os detalhes do jogo escolhido.")
        return details

    @staticmethod
    def _build_placeholder_player_stats(players: list[dict[str, Any]], champions: list[str], team_name: str) -> list[PlayerChampionStats]:
        role_order = ["top", "jungle", "mid", "adc", "support"]
        results: list[PlayerChampionStats] = []
        by_role: dict[str, dict[str, Any]] = {}
        for p in players:
            role = str(p.get("role") or "").strip().lower()
            if role:
                by_role[role] = p

        for idx, champion in enumerate(champions):
            role = role_order[idx]
            found = by_role.get(role, {})
            name = found.get("player_name") or f"{team_name} {role.title()}"
            # placeholder neutro, com leve bump por presença explícita de player
            comfort = 5.4 if found else 5.0
            results.append(
                PlayerChampionStats(
                    player_name=str(name),
                    champion_name=champion,
                    games=0,
                    win_rate=0.5,
                    kda=0.0,
                    kill_participation=0.0,
                    deaths_avg=0.0,
                    gold_diff_15=0.0,
                    cs_diff_15=0.0,
                    comfort_score=comfort,
                    source="leaguepedia_link_placeholder",
                )
            )
        return results
