from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from bs4 import BeautifulSoup

from app.core.config import settings
from app.services.http_client import ResilientHTTPClient
from app.utils.normalization import normalize_champion_name


class DeepLolClient:
    def __init__(self) -> None:
        self.enabled = settings.deeplol_enabled
        self.base_url = settings.deeplol_base_url.rstrip("/")
        self.timeout = settings.deeplol_timeout
        self.default_region = settings.deeplol_preferred_region
        self.headers = {
            "User-Agent": "Mozilla/5.0 (compatible; LoLDraftBot/0.4.1; +https://developer.riotgames.com/)",
            "Accept-Language": "en-US,en;q=0.9",
        }
        self.http = ResilientHTTPClient(timeout=self.timeout, headers=self.headers, follow_redirects=True)

    def build_summoner_url(self, game_name: str, tag_line: str, region: str | None = None) -> str:
        region = (region or self.default_region).lower()
        slug = quote(f"{game_name}-{tag_line}")
        return f"{self.base_url}/summoner/{region}/{slug}"

    async def fetch_player_page(self, game_name: str, tag_line: str, region: str | None = None) -> str | None:
        if not self.enabled:
            return None
        url = self.build_summoner_url(game_name, tag_line, region)
        try:
            return await self.http.get_text(url)
        except Exception:
            return None

    async def extract_player_signals(self, game_name: str, tag_line: str, champion_name: str, region: str | None = None) -> dict[str, Any]:
        champion_name = normalize_champion_name(champion_name)
        html = await self.fetch_player_page(game_name, tag_line, region)
        if not html:
            return {
                "source": "deeplol_unavailable",
                "region": (region or self.default_region).upper(),
                "profile_url": self.build_summoner_url(game_name, tag_line, region),
            }

        text = self._clean_text(html)
        ai_score = self._extract_float(text, [r"AI\s*Score\s*([0-9]+(?:\.[0-9]+)?)", r"AIScore\s*([0-9]+(?:\.[0-9]+)?)"])
        overall_winrate = self._extract_percent(text, [r"Win\s*Rate\s*([0-9]+(?:\.[0-9]+)?)%"])
        champion_winrate = self._extract_champion_percent(text, champion_name)
        games = self._extract_champion_games(text, champion_name)
        pick_score = self._extract_float(text, [rf"{re.escape(champion_name)}.*?(?:Score|Rating)\s*([0-9]+(?:\.[0-9]+)?)"])

        return {
            "source": "deeplol_best_effort",
            "region": (region or self.default_region).upper(),
            "profile_url": self.build_summoner_url(game_name, tag_line, region),
            "ai_score": ai_score,
            "overall_win_rate": overall_winrate,
            "champion_win_rate": champion_winrate,
            "champion_games": games,
            "pick_score": pick_score,
        }

    def _clean_text(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        pieces = [soup.get_text(" ", strip=True)]
        for script in soup.find_all("script"):
            if script.string:
                pieces.append(script.string)
        return " ".join(pieces)

    @staticmethod
    def _extract_float(text: str, patterns: list[str]) -> float | None:
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue
        return None

    @staticmethod
    def _extract_percent(text: str, patterns: list[str]) -> float | None:
        value = DeepLolClient._extract_float(text, patterns)
        return round(value / 100, 4) if value is not None and value > 1 else value

    @staticmethod
    def _extract_champion_percent(text: str, champion_name: str) -> float | None:
        patterns = [
            rf"{re.escape(champion_name)}[^%]{{0,120}}?([0-9]+(?:\.[0-9]+)?)%",
            rf"{re.escape(champion_name)}.*?Win\s*Rate\s*([0-9]+(?:\.[0-9]+)?)%",
        ]
        return DeepLolClient._extract_percent(text, patterns)

    @staticmethod
    def _extract_champion_games(text: str, champion_name: str) -> int | None:
        patterns = [
            rf"{re.escape(champion_name)}[^0-9]{{0,80}}([0-9]+)\s*games",
            rf"{re.escape(champion_name)}[^0-9]{{0,80}}([0-9]+)\s*matches",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                try:
                    return int(match.group(1))
                except ValueError:
                    continue
        return None
