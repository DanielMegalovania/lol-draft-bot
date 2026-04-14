from __future__ import annotations

import re
import unicodedata

CHAMPION_ALIASES = {
    "wukong": "MonkeyKing",
    "monkeyking": "MonkeyKing",
    "tahmkench": "Tahm Kench",
    "leesin": "Lee Sin",
    "jarvan": "Jarvan IV",
    "jarvaniv": "Jarvan IV",
    "drmundo": "Dr. Mundo",
    "masteryi": "Master Yi",
    "missfortune": "Miss Fortune",
    "xinzhao": "Xin Zhao",
    "twistedfate": "Twisted Fate",
    "velkoz": "Vel'Koz",
    "khazix": "Kha'Zix",
    "reksai": "Rek'Sai",
    "chogath": "Cho'Gath",
    "kogmaw": "Kog'Maw",
    "belveth": "Bel'Veth",
    "nunu": "Nunu & Willump",
    "nunuandwillump": "Nunu & Willump",
}

TEAM_ALIASES = {
    "t1": "T1",
    "sk telecom t1": "T1",
    "geng": "Gen.G",
    "gen g": "Gen.G",
    "gen.g": "Gen.G",
    "hanwha life esports": "Hanwha Life Esports",
    "hle": "Hanwha Life Esports",
    "dplus kia": "Dplus KIA",
    "dk": "Dplus KIA",
    "kt": "KT Rolster",
    "kt rolster": "KT Rolster",
}


def slugify_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.lower()
    normalized = re.sub(r"[^a-z0-9]+", "", normalized)
    return normalized


def title_preserving_roman(value: str) -> str:
    words = re.split(r"\s+", value.strip())
    fixed = []
    for word in words:
        if word.upper() in {"I", "II", "III", "IV", "V", "VI"}:
            fixed.append(word.upper())
        else:
            fixed.append(word[:1].upper() + word[1:].lower() if word else word)
    return " ".join(fixed)


def normalize_champion_name(name: str) -> str:
    compact = slugify_name(name)
    if compact in CHAMPION_ALIASES:
        return CHAMPION_ALIASES[compact]
    if not name:
        return name
    name = re.sub(r"\s+", " ", name).strip()
    return title_preserving_roman(name)


def normalize_team_name(name: str) -> str:
    compact = slugify_name(name)
    if compact in TEAM_ALIASES:
        return TEAM_ALIASES[compact]
    if not name:
        return name
    cleaned = re.sub(r"\s+", " ", name).strip()
    return cleaned
