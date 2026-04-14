from __future__ import annotations

from typing import Any, List, Literal

from pydantic import BaseModel, Field


class PlayerChampionStats(BaseModel):
    player_name: str
    champion_name: str
    games: int = 0
    win_rate: float = 0.5
    kda: float = 0.0
    kill_participation: float = 0.0
    deaths_avg: float = 0.0
    gold_diff_15: float = 0.0
    cs_diff_15: float = 0.0
    comfort_score: float = 5.0
    source: str | None = None
    riot_id: str | None = None
    tag_line: str | None = None
    deeplol_ai_score: float | None = None
    deeplol_pick_score: float | None = None


class TeamRecentStats(BaseModel):
    team_name: str
    games_sample: int = 0
    avg_kills: float = 0.0
    avg_deaths: float = 0.0
    avg_towers: float = 0.0
    avg_dragons: float = 0.0
    avg_heralds: float = 0.0
    avg_barons: float = 0.0
    first_blood_rate: float = 0.0
    first_tower_rate: float = 0.0
    win_rate_recent: float = 0.0
    avg_void_grubs: float = 0.0
    avg_atakhans: float = 0.0


class DraftInput(BaseModel):
    side: str
    team_name: str
    champions: List[str]
    player_stats: List[PlayerChampionStats] = Field(default_factory=list)
    team_recent: TeamRecentStats


class ManualAnalyzeRequest(BaseModel):
    blue_team_name: str
    red_team_name: str
    blue_champions: List[str]
    red_champions: List[str]
    blue_player_stats: List[PlayerChampionStats] = Field(default_factory=list)
    red_player_stats: List[PlayerChampionStats] = Field(default_factory=list)
    blue_team_recent: TeamRecentStats | None = None
    red_team_recent: TeamRecentStats | None = None
    analysis_mode: Literal["soloq", "competitive"] = "soloq"


class AnalyzeResponse(BaseModel):
    blue_score: float
    red_score: float
    blue_win_probability: float
    red_win_probability: float
    blue_strengths: List[str]
    red_strengths: List[str]
    blue_weaknesses: List[str]
    red_weaknesses: List[str]
    matchup_notes: List[str]


class RiotPlayerSummaryResponse(BaseModel):
    game_name: str
    tag_line: str
    puuid: str
    summoner_level: int | None = None
    ranked_entries: List[dict[str, Any]]
    top_masteries: List[dict[str, Any]]
    recent_match_ids: List[str]


class IngestPlayerResponse(BaseModel):
    game_name: str
    tag_line: str
    puuid: str
    requested_matches: int
    new_matches_saved: int
    match_ids: List[str]


class PlayerChampionWinrateResponse(BaseModel):
    game_name: str
    tag_line: str
    champion_name: str
    games: int
    win_rate: float
    avg_kills: float
    avg_deaths: float
    avg_assists: float
    avg_vision_score: float
    avg_damage_per_minute: float
    avg_kill_participation: float
    sample_size_ok: bool
    source: str


class LeaguepediaUpcomingMatch(BaseModel):
    overview_page: str | None = None
    team1: str | None = None
    team2: str | None = None
    best_of: str | None = None
    date_utc: str | None = None
    tab: str | None = None
    npage: str | None = None
    tournament_name: str | None = None
    league: str | None = None
    region: str | None = None


class LeaguepediaUpcomingMatchesResponse(BaseModel):
    source: str
    count: int
    matches: List[LeaguepediaUpcomingMatch]


class LeaguepediaTeamRecentStatsResponse(TeamRecentStats):
    source: str
    raw_games: List[dict[str, Any]] = Field(default_factory=list)


class LeaguepediaDraftGameResponse(BaseModel):
    source: str
    overview_page: str
    count: int
    games: List[dict[str, Any]]


class AutoPlayerPick(BaseModel):
    riot_id: str = Field(description="Game name / Riot ID sem a tag")
    tag_line: str = Field(description="Tag line do Riot ID")
    champion_name: str
    role: Literal["top", "jungle", "mid", "adc", "support"] | None = None
    player_display_name: str | None = None
    soloq_match_count: int = 20
    queue: int | None = None
    deeplol_region: str | None = None


class AutoAnalyzeRequest(BaseModel):
    blue_team_name: str
    red_team_name: str
    blue_players: List[AutoPlayerPick]
    red_players: List[AutoPlayerPick]
    blue_leaguepedia_team_name: str | None = None
    red_leaguepedia_team_name: str | None = None
    leaguepedia_recent_games: int = 8
    include_deeplol: bool = True
    soloq_fallback_team_stats: bool = True
    analysis_mode: Literal["auto", "soloq", "competitive"] = "auto"


class AutoAnalyzeResponse(BaseModel):
    source: str
    blue_team_name: str
    red_team_name: str
    analysis_mode: str
    blue_score: float
    red_score: float
    blue_win_probability: float
    red_win_probability: float
    blue_strengths: List[str]
    red_strengths: List[str]
    blue_weaknesses: List[str]
    red_weaknesses: List[str]
    matchup_notes: List[str]
    blue_player_stats: List[PlayerChampionStats]
    red_player_stats: List[PlayerChampionStats]
    blue_team_recent: TeamRecentStats
    red_team_recent: TeamRecentStats
    debug: dict[str, Any] = Field(default_factory=dict)


class CompetitiveLinkAnalyzeRequest(BaseModel):
    url: str
    recent_games: int = 8
    game_number: int | None = None


class CompetitiveLinkAnalyzeResponse(BaseModel):
    source: str
    analysis_mode: str
    resolved: dict[str, Any]
    blue_team_name: str
    red_team_name: str
    blue_champions: List[str]
    red_champions: List[str]
    blue_player_stats: List[PlayerChampionStats]
    red_player_stats: List[PlayerChampionStats]
    blue_team_recent: TeamRecentStats
    red_team_recent: TeamRecentStats
    result: AnalyzeResponse
    debug: dict[str, Any] = Field(default_factory=dict)
