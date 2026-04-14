from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.schemas import (
    AnalyzeResponse,
    AutoAnalyzeRequest,
    AutoAnalyzeResponse,
    CompetitiveLinkAnalyzeRequest,
    CompetitiveLinkAnalyzeResponse,
    DraftInput,
    IngestPlayerResponse,
    LeaguepediaDraftGameResponse,
    LeaguepediaTeamRecentStatsResponse,
    LeaguepediaUpcomingMatchesResponse,
    ManualAnalyzeRequest,
    PlayerChampionWinrateResponse,
    RiotPlayerSummaryResponse,
    TeamRecentStats,
)
from app.services.analyzer import DraftAnalyzerService
from app.services.auto_analysis import AutoAnalysisService
from app.services.cache import CacheService
from app.services.competitive_link_analysis import CompetitiveLinkAnalysisService
from app.services.datadragon import DataDragonService
from app.services.ingestion import IngestionService
from app.services.leaguepedia_client import LeaguepediaClient
from app.services.leaguepedia_stats import LeaguepediaStatsService
from app.services.player_stats import PlayerStatsService
from app.services.riot_client import RiotAPIClient
from app.utils.normalization import normalize_champion_name, normalize_team_name

router = APIRouter()
riot_client = RiotAPIClient()
analyzer = DraftAnalyzerService()
auto_analysis = AutoAnalysisService()
dd_service = DataDragonService()
cache = CacheService()
ingestion = IngestionService()
player_stats_service = PlayerStatsService()
leaguepedia = LeaguepediaClient()
leaguepedia_stats = LeaguepediaStatsService()
competitive_link_analysis = CompetitiveLinkAnalysisService()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "v4.1"}


@router.get("/meta/normalize")
async def normalize_meta(champion_name: str | None = None, team_name: str | None = None) -> dict:
    return {
        "champion_name": normalize_champion_name(champion_name) if champion_name else None,
        "team_name": normalize_team_name(team_name) if team_name else None,
    }


@router.get("/riot/player-summary", response_model=RiotPlayerSummaryResponse)
async def player_summary(game_name: str, tag_line: str):
    cache_key = f"player-summary:{game_name}:{tag_line}"
    cached = await cache.get_json(cache_key)
    if cached:
        return cached
    try:
        data = await riot_client.get_player_summary(game_name=game_name, tag_line=tag_line)
        await cache.set_json(cache_key, data)
        return data
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/riot/ingest-player", response_model=IngestPlayerResponse)
async def ingest_player(game_name: str, tag_line: str, count: int = 20, queue: int | None = None, db: AsyncSession = Depends(get_db)):
    try:
        data = await ingestion.ingest_recent_matches(db=db, game_name=game_name, tag_line=tag_line, count=count, queue=queue)
        await cache.set_json(f"ingest:{game_name}:{tag_line}:{count}:{queue}", data)
        return data
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/riot/player-champion-winrate", response_model=PlayerChampionWinrateResponse)
async def player_champion_winrate(game_name: str, tag_line: str, champion_name: str, last_n: int = 20, queue: int | None = None, refresh: bool = False, db: AsyncSession = Depends(get_db)):
    champion_name = normalize_champion_name(champion_name)
    cache_key = f"champion-wr:{game_name}:{tag_line}:{champion_name}:{last_n}:{queue}"
    if not refresh:
        cached = await cache.get_json(cache_key)
        if cached:
            return cached

    try:
        player = await player_stats_service.resolve_player_by_riot_id(db, game_name, tag_line)
        source = "database"
        if player is None:
            await ingestion.ingest_recent_matches(db=db, game_name=game_name, tag_line=tag_line, count=max(last_n, 20), queue=queue)
            player = await player_stats_service.resolve_player_by_riot_id(db, game_name, tag_line)
            source = "database_after_ingest"

        if player is None:
            raise HTTPException(status_code=404, detail="Jogador não encontrado após ingestão.")

        stats = await player_stats_service.get_player_champion_stats(db=db, puuid=player.puuid, champion_name=champion_name, last_n=last_n, queue_id=queue)
        result = {"game_name": game_name, "tag_line": tag_line, "champion_name": champion_name, **stats, "source": source}
        await cache.set_json(cache_key, result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/riot/champions")
async def champions(locale: str = "en_US"):
    try:
        cache_key = f"champions:{locale}"
        cached = await cache.get_json(cache_key)
        if cached:
            return cached
        data = await dd_service.get_champion_list(locale=locale)
        await cache.set_json(cache_key, data, ttl=86400)
        return data
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze/manual", response_model=AnalyzeResponse)
async def analyze_manual(payload: ManualAnalyzeRequest):
    try:
        blue_recent = payload.blue_team_recent or TeamRecentStats(team_name=normalize_team_name(payload.blue_team_name))
        red_recent = payload.red_team_recent or TeamRecentStats(team_name=normalize_team_name(payload.red_team_name))

        blue = DraftInput(
            side="blue",
            team_name=normalize_team_name(payload.blue_team_name),
            champions=[normalize_champion_name(c) for c in payload.blue_champions],
            player_stats=payload.blue_player_stats,
            team_recent=blue_recent,
        )
        red = DraftInput(
            side="red",
            team_name=normalize_team_name(payload.red_team_name),
            champions=[normalize_champion_name(c) for c in payload.red_champions],
            player_stats=payload.red_player_stats,
            team_recent=red_recent,
        )
        return analyzer.analyze(blue, red, mode=payload.analysis_mode)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze/auto-v4", response_model=AutoAnalyzeResponse)
async def analyze_auto_v4(payload: AutoAnalyzeRequest, db: AsyncSession = Depends(get_db)):
    try:
        cache_key = f"auto-v4:{payload.model_dump_json()}"
        cached = await cache.get_json(cache_key)
        if cached:
            return cached
        result = await auto_analysis.analyze(db, payload)
        dumped = result.model_dump()
        await cache.set_json(cache_key, dumped, ttl=600)
        return dumped
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc




@router.post("/analyze/competitive-link-v42", response_model=CompetitiveLinkAnalyzeResponse)
async def analyze_competitive_link_v42(payload: CompetitiveLinkAnalyzeRequest):
    try:
        cache_key = f"competitive-link-v42:{payload.model_dump_json()}"
        cached = await cache.get_json(cache_key)
        if cached:
            return cached
        result = await competitive_link_analysis.analyze_from_link(
            url=payload.url,
            recent_games=payload.recent_games,
            game_number=payload.game_number,
        )
        await cache.set_json(cache_key, result, ttl=600)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/leaguepedia/upcoming-matches", response_model=LeaguepediaUpcomingMatchesResponse)
async def leaguepedia_upcoming_matches(limit: int = 10):
    cache_key = f"leaguepedia:upcoming:{limit}"
    cached = await cache.get_json(cache_key)
    if cached:
        return cached
    try:
        matches = await leaguepedia.upcoming_matches(limit=limit)
        result = {"source": "leaguepedia", "count": len(matches), "matches": matches}
        await cache.set_json(cache_key, result, ttl=300)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/leaguepedia/team-recent-stats", response_model=LeaguepediaTeamRecentStatsResponse)
async def leaguepedia_team_recent_stats(team_name: str, limit: int = 10, refresh: bool = False):
    team_name = normalize_team_name(team_name)
    cache_key = f"leaguepedia:team-stats:{team_name}:{limit}"
    if not refresh:
        cached = await cache.get_json(cache_key)
        if cached:
            return cached
    try:
        result = await leaguepedia_stats.get_team_recent_stats(team_name=team_name, limit=limit)
        await cache.set_json(cache_key, result.model_dump(), ttl=300)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/leaguepedia/draft-games", response_model=LeaguepediaDraftGameResponse)
async def leaguepedia_draft_games(overview_page: str, limit: int = 5):
    cache_key = f"leaguepedia:draft:{overview_page}:{limit}"
    cached = await cache.get_json(cache_key)
    if cached:
        return cached
    try:
        games = await leaguepedia.game_draft(overview_page=overview_page, limit=limit)
        result = {"source": "leaguepedia", "overview_page": overview_page, "count": len(games), "games": games}
        await cache.set_json(cache_key, result, ttl=300)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
