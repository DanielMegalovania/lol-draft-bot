from __future__ import annotations

SOLOQ_WEIGHTS = {
    "early": 0.9,
    "mid": 1.0,
    "late": 1.0,
    "engage": 0.9,
    "peel": 0.7,
    "poke": 0.6,
    "waveclear": 0.6,
    "pick": 1.1,
    "dive": 0.9,
    "frontline": 0.8,
    "scaling": 0.9,
    "cc": 0.8,
    "blue_side_bonus": 0.2,
    "player_multiplier": 1.15,
    "team_form_multiplier": 0.95,
}

COMPETITIVE_WEIGHTS = {
    "early": 0.8,
    "mid": 1.0,
    "late": 1.15,
    "engage": 1.15,
    "peel": 0.9,
    "poke": 0.5,
    "waveclear": 0.8,
    "pick": 0.85,
    "dive": 0.7,
    "frontline": 1.1,
    "scaling": 1.15,
    "cc": 0.9,
    "blue_side_bonus": 0.25,
    "player_multiplier": 1.0,
    "team_form_multiplier": 1.15,
}


def get_weights(mode: str) -> dict[str, float]:
    normalized = (mode or "soloq").lower()
    if normalized == "competitive":
        return COMPETITIVE_WEIGHTS
    return SOLOQ_WEIGHTS
