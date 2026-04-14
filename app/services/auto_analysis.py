from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import AutoAnalyzeRequest, AutoAnalyzeResponse, DraftInput, PlayerChampionStats, TeamRecentStats
from app.services.analyzer import DraftAnalyzerService
from app.services.deeplol_client import DeepLolClient
from app.services.ingestion import IngestionService
from app.services.leaguepedia_stats import LeaguepediaStatsService
from app.services.player_stats import PlayerStatsService
from app.utils.normalization import normalize_champion_name, normalize_team_name


class AutoAnalysisService:
    def __init__(self) -> None:
        self.ingestion = IngestionService()
        self.player_stats = PlayerStatsService()
        self.leaguepedia_stats = LeaguepediaStatsService()
        self.deeplol = DeepLolClient()
        self.analyzer = DraftAnalyzerService()

    async def analyze(self, db: AsyncSession, payload: AutoAnalyzeRequest) -> AutoAnalyzeResponse:
        if len(payload.blue_players) != 5 or len(payload.red_players) != 5:
            raise ValueError("A análise automática espera exatamente 5 jogadores por lado.")

        mode = self._resolve_mode(payload)
        blue_team_name = normalize_team_name(payload.blue_team_name)
        red_team_name = normalize_team_name(payload.red_team_name)

        blue_player_stats = await self._build_team_player_stats(db, payload.blue_players, include_deeplol=payload.include_deeplol)
        red_player_stats = await self._build_team_player_stats(db, payload.red_players, include_deeplol=payload.include_deeplol)

        blue_team_recent = await self._build_team_recent_stats(
            team_name=blue_team_name,
            leaguepedia_team_name=payload.blue_leaguepedia_team_name,
            players=blue_player_stats,
            soloq_fallback=payload.soloq_fallback_team_stats,
            recent_games=payload.leaguepedia_recent_games,
        )
        red_team_recent = await self._build_team_recent_stats(
            team_name=red_team_name,
            leaguepedia_team_name=payload.red_leaguepedia_team_name,
            players=red_player_stats,
            soloq_fallback=payload.soloq_fallback_team_stats,
            recent_games=payload.leaguepedia_recent_games,
        )

        blue = DraftInput(
            side="blue",
            team_name=blue_team_name,
            champions=[normalize_champion_name(p.champion_name) for p in payload.blue_players],
            player_stats=blue_player_stats,
            team_recent=blue_team_recent,
        )
        red = DraftInput(
            side="red",
            team_name=red_team_name,
            champions=[normalize_champion_name(p.champion_name) for p in payload.red_players],
            player_stats=red_player_stats,
            team_recent=red_team_recent,
        )

        result = self.analyzer.analyze(blue, red, mode=mode)
        debug = {
            "blue_sources": [p.source for p in blue_player_stats],
            "red_sources": [p.source for p in red_player_stats],
            "leaguepedia_blue": bool(payload.blue_leaguepedia_team_name),
            "leaguepedia_red": bool(payload.red_leaguepedia_team_name),
            "deeplol_enabled": payload.include_deeplol,
        }

        return AutoAnalyzeResponse(
            source="riot+leaguepedia+deeplol_best_effort",
            blue_team_name=blue_team_name,
            red_team_name=red_team_name,
            analysis_mode=mode,
            blue_score=result.blue_score,
            red_score=result.red_score,
            blue_win_probability=result.blue_win_probability,
            red_win_probability=result.red_win_probability,
            blue_strengths=result.blue_strengths,
            red_strengths=result.red_strengths,
            blue_weaknesses=result.blue_weaknesses,
            red_weaknesses=result.red_weaknesses,
            matchup_notes=result.matchup_notes,
            blue_player_stats=blue_player_stats,
            red_player_stats=red_player_stats,
            blue_team_recent=blue_team_recent,
            red_team_recent=red_team_recent,
            debug=debug,
        )

    def _resolve_mode(self, payload: AutoAnalyzeRequest) -> str:
        if payload.analysis_mode in {"soloq", "competitive"}:
            return payload.analysis_mode
        if payload.blue_leaguepedia_team_name or payload.red_leaguepedia_team_name:
            return "competitive"
        return "soloq"

    async def _build_team_player_stats(self, db: AsyncSession, players: list, include_deeplol: bool) -> list[PlayerChampionStats]:
        results: list[PlayerChampionStats] = []
        for entry in players:
            champion_name = normalize_champion_name(entry.champion_name)
            await self.ingestion.ingest_recent_matches(
                db=db,
                game_name=entry.riot_id,
                tag_line=entry.tag_line,
                count=max(10, entry.soloq_match_count),
                queue=entry.queue,
            )
            player = await self.player_stats.resolve_player_by_riot_id(db, entry.riot_id, entry.tag_line)
            if player is None:
                raise ValueError(f"Não foi possível resolver o jogador {entry.riot_id}#{entry.tag_line} após a ingestão.")

            stats = await self.player_stats.get_player_champion_stats(
                db=db,
                puuid=player.puuid,
                champion_name=champion_name,
                last_n=entry.soloq_match_count,
                queue_id=entry.queue,
            )
            deeplol = {}
            if include_deeplol:
                deeplol = await self.deeplol.extract_player_signals(
                    game_name=entry.riot_id,
                    tag_line=entry.tag_line,
                    champion_name=champion_name,
                    region=entry.deeplol_region,
                )

            kda = round((stats["avg_kills"] + stats["avg_assists"]) / max(stats["avg_deaths"], 1), 2) if stats["games"] else 0.0
            comfort = self._compose_comfort_score(stats, deeplol)
            display_name = entry.player_display_name or entry.riot_id
            results.append(
                PlayerChampionStats(
                    player_name=display_name,
                    champion_name=champion_name,
                    games=stats["games"],
                    win_rate=round(stats["win_rate"], 4),
                    kda=kda,
                    kill_participation=round(stats["avg_kill_participation"], 4),
                    deaths_avg=round(stats["avg_deaths"], 2),
                    gold_diff_15=0.0,
                    cs_diff_15=0.0,
                    comfort_score=comfort,
                    source=self._merge_sources(stats, deeplol),
                    riot_id=entry.riot_id,
                    tag_line=entry.tag_line,
                    deeplol_ai_score=deeplol.get("ai_score"),
                    deeplol_pick_score=deeplol.get("pick_score"),
                )
            )
        return results

    async def _build_team_recent_stats(self, *, team_name: str, leaguepedia_team_name: str | None, players: list[PlayerChampionStats], soloq_fallback: bool, recent_games: int) -> TeamRecentStats:
        if leaguepedia_team_name:
            stats = await self.leaguepedia_stats.get_team_recent_stats(normalize_team_name(leaguepedia_team_name), limit=recent_games)
            return TeamRecentStats(**stats.model_dump(exclude={"source", "raw_games"}))
        if soloq_fallback:
            return self._fallback_team_stats(team_name=team_name, players=players)
        return TeamRecentStats(team_name=team_name)

    @staticmethod
    def _fallback_team_stats(team_name: str, players: list[PlayerChampionStats]) -> TeamRecentStats:
        games_sample = max((p.games for p in players), default=0)
        avg_wr = sum(p.win_rate for p in players) / len(players) if players else 0.5
        avg_kp = sum(p.kill_participation for p in players) / len(players) if players else 0.5
        avg_deaths = sum(p.deaths_avg for p in players) / len(players) if players else 5.0
        return TeamRecentStats(
            team_name=team_name,
            games_sample=games_sample,
            avg_kills=round(12.0 + avg_wr * 8, 2),
            avg_deaths=round(max(5.0, avg_deaths * 1.8), 2),
            avg_towers=round(5.5 + (avg_wr - 0.5) * 8, 2),
            avg_dragons=round(2.0 + (avg_wr - 0.5) * 3, 2),
            avg_heralds=0.8,
            avg_barons=round(0.6 + (avg_wr - 0.5) * 1.2, 2),
            first_blood_rate=round(min(max(0.35, avg_kp), 0.75), 4),
            first_tower_rate=round(min(max(0.35, avg_wr + 0.05), 0.75), 4),
            win_rate_recent=round(avg_wr, 4),
            avg_void_grubs=1.6,
            avg_atakhans=0.2,
        )

    @staticmethod
    def _compose_comfort_score(stats: dict[str, Any], deeplol: dict[str, Any]) -> float:
        comfort = 5.0
        games = stats.get("games", 0)
        wr = stats.get("win_rate", 0.5)
        comfort += min(games / 8, 2.0)
        comfort += (wr - 0.5) * 6

        ai_score = deeplol.get("ai_score")
        if isinstance(ai_score, (int, float)):
            comfort += max(min((float(ai_score) - 50) / 20, 2.0), -2.0)

        champion_wr = deeplol.get("champion_win_rate")
        if isinstance(champion_wr, (int, float)):
            value = float(champion_wr)
            if value > 1:
                value = value / 100
            comfort += (value - 0.5) * 4

        return round(max(1.0, min(10.0, comfort)), 2)

    @staticmethod
    def _merge_sources(stats: dict[str, Any], deeplol: dict[str, Any]) -> str:
        parts = ["riot_db"] if stats.get("games", 0) >= 0 else []
        if deeplol.get("source"):
            parts.append(str(deeplol["source"]))
        return "+".join(parts)
