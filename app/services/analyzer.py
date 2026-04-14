from __future__ import annotations

from app.data.champion_profiles import CHAMPION_PROFILES, PAIR_SYNERGIES
from app.models.schemas import AnalyzeResponse, DraftInput, PlayerChampionStats, TeamRecentStats
from app.services.weights import get_weights
from app.utils.helpers import clamp, logistic, safe_mean
from app.utils.normalization import normalize_champion_name


class DraftAnalyzerService:
    def _attrs(self, champions: list[str]) -> dict:
        profiles = []
        normalized_names = [normalize_champion_name(name) for name in champions]
        for name in normalized_names:
            if name not in CHAMPION_PROFILES:
                raise ValueError(f"Campeão '{name}' não cadastrado na base inicial.")
            profiles.append(CHAMPION_PROFILES[name])

        return {
            "early": safe_mean(p["early"] for p in profiles),
            "mid": safe_mean(p["mid"] for p in profiles),
            "late": safe_mean(p["late"] for p in profiles),
            "engage": safe_mean(p["engage"] for p in profiles),
            "peel": safe_mean(p["peel"] for p in profiles),
            "poke": safe_mean(p["poke"] for p in profiles),
            "waveclear": safe_mean(p["waveclear"] for p in profiles),
            "pick": safe_mean(p["pick"] for p in profiles),
            "dive": safe_mean(p["dive"] for p in profiles),
            "frontline": safe_mean(p["frontline"] for p in profiles),
            "scaling": safe_mean(p["scaling"] for p in profiles),
            "ap_balance": sum(p["ap"] for p in profiles),
            "ad_balance": sum(p["ad"] for p in profiles),
            "cc": safe_mean(p["cc"] for p in profiles),
            "ease": safe_mean(p["ease"] for p in profiles),
            "tags": [tag for p in profiles for tag in p["tags"]],
        }

    def _synergy(self, champions: list[str]) -> tuple[float, list[str]]:
        champions = [normalize_champion_name(c) for c in champions]
        score = 0.0
        notes: list[str] = []

        for i in range(len(champions)):
            for j in range(i + 1, len(champions)):
                pair = (champions[i], champions[j])
                reverse = (champions[j], champions[i])
                if pair in PAIR_SYNERGIES:
                    s, n = PAIR_SYNERGIES[pair]
                    score += s
                    notes.append(n)
                elif reverse in PAIR_SYNERGIES:
                    s, n = PAIR_SYNERGIES[reverse]
                    score += s
                    notes.append(n)

        tags = [tag for c in champions for tag in CHAMPION_PROFILES[c]["tags"]]
        if tags.count("engage") >= 2:
            score += 1.0
            notes.append("A composição tem múltiplas formas de iniciar luta.")
        if tags.count("pick") >= 2:
            score += 0.8
            notes.append("A composição ameaça pickoffs e rotação lateral.")
        if (tags.count("tank") + tags.count("warden")) >= 1 and ("adc" in tags or "hypercarry" in tags):
            score += 1.0
            notes.append("Existe proteção razoável para o carry principal.")
        return score, notes

    def _player_score(self, player_stats: list[PlayerChampionStats]) -> tuple[float, list[str]]:
        if not player_stats:
            return 0.0, []

        total = 0.0
        notes = []
        for p in player_stats:
            wr_component = (p.win_rate - 0.5) * 10
            sample_component = clamp(p.games / 20, 0, 1.5)
            lane_component = (p.gold_diff_15 / 500) + (p.cs_diff_15 / 10)
            raw = p.comfort_score + wr_component + sample_component + lane_component
            total += raw
            notes.append(f"{p.player_name} com {p.champion_name}: WR {p.win_rate:.0%} em {p.games} jogos, conforto {p.comfort_score:.1f}/10.")
        return total / len(player_stats), notes

    def _team_form(self, team: TeamRecentStats) -> tuple[float, list[str]]:
        score = 0.0
        score += (team.win_rate_recent - 0.5) * 8
        score += (team.avg_kills - team.avg_deaths) / 5
        score += (team.avg_towers - 5) / 2
        score += (team.avg_dragons - 2) / 1.5
        score += (team.avg_barons - 0.6) / 1.2
        score += (team.first_blood_rate - 0.5) * 2
        score += (team.first_tower_rate - 0.5) * 2
        notes = [
            f"{team.team_name} recentemente: {team.avg_kills:.1f} kills, {team.avg_towers:.1f} torres, {team.avg_dragons:.1f} dragões.",
            f"First blood {team.first_blood_rate:.0%}, first tower {team.first_tower_rate:.0%}, WR {team.win_rate_recent:.0%}.",
        ]
        return score, notes

    def _weighted_score(self, attrs: dict, weights: dict[str, float]) -> float:
        score = 0.0
        for key in ["early", "mid", "late", "engage", "peel", "poke", "waveclear", "pick", "dive", "frontline", "scaling", "cc"]:
            score += attrs[key] * weights[key]

        damage_gap = abs(attrs["ap_balance"] - attrs["ad_balance"])
        if damage_gap > 20:
            score -= 1.0
        elif damage_gap > 12:
            score -= 0.5
        return score

    def _strengths(self, attrs: dict) -> list[str]:
        strengths = []
        if attrs["engage"] >= 6.5:
            strengths.append("forte capacidade de engage")
        if attrs["peel"] >= 5.5:
            strengths.append("boa proteção para carries")
        if attrs["late"] >= 7.5:
            strengths.append("escala bem para o late game")
        if attrs["waveclear"] >= 6.5:
            strengths.append("bom controle de waves")
        if attrs["pick"] >= 6.5:
            strengths.append("ameaça consistente de pickoff")
        if attrs["frontline"] >= 6.0:
            strengths.append("linha de frente sólida")
        return strengths

    def _weaknesses(self, attrs: dict) -> list[str]:
        weaknesses = []
        if attrs["frontline"] <= 4.0:
            weaknesses.append("linha de frente frágil")
        if attrs["peel"] <= 3.5:
            weaknesses.append("pouca proteção para o carry")
        if attrs["waveclear"] <= 4.0:
            weaknesses.append("waveclear limitado")
        if attrs["late"] <= 4.5:
            weaknesses.append("perde força em jogo muito longo")
        if attrs["ease"] <= 5.0:
            weaknesses.append("execução mais difícil")
        return weaknesses

    def analyze(self, blue: DraftInput, red: DraftInput, mode: str = "soloq") -> AnalyzeResponse:
        weights = get_weights(mode)

        blue_attrs = self._attrs(blue.champions)
        red_attrs = self._attrs(red.champions)

        blue_syn_score, blue_syn_notes = self._synergy(blue.champions)
        red_syn_score, red_syn_notes = self._synergy(red.champions)

        blue_player_score, blue_player_notes = self._player_score(blue.player_stats)
        red_player_score, red_player_notes = self._player_score(red.player_stats)

        blue_form_score, blue_form_notes = self._team_form(blue.team_recent)
        red_form_score, red_form_notes = self._team_form(red.team_recent)

        blue_total = self._weighted_score(blue_attrs, weights) + blue_syn_score + (blue_player_score * weights["player_multiplier"]) + (blue_form_score * weights["team_form_multiplier"]) + weights["blue_side_bonus"]
        red_total = self._weighted_score(red_attrs, weights) + red_syn_score + (red_player_score * weights["player_multiplier"]) + (red_form_score * weights["team_form_multiplier"])

        if blue_attrs["engage"] > red_attrs["peel"] + 1.0:
            blue_total += 1.2
        if red_attrs["late"] > blue_attrs["late"] + 1.0:
            red_total += 1.0
        if blue_attrs["pick"] > red_attrs["waveclear"] + 1.0:
            blue_total += 0.7
        if red_attrs["frontline"] > blue_attrs["frontline"] + 1.0 and red_attrs["scaling"] >= blue_attrs["scaling"]:
            red_total += 0.8

        diff = (blue_total - red_total) / 6
        blue_prob = logistic(diff)
        red_prob = 1 - blue_prob

        matchup_notes = [
            f"Modo de análise: {mode}.",
            f"Bônus de lado azul aplicado: {weights['blue_side_bonus']}.",
            *blue_syn_notes[:2],
            *red_syn_notes[:2],
        ]

        return AnalyzeResponse(
            blue_score=round(blue_total, 2),
            red_score=round(red_total, 2),
            blue_win_probability=round(blue_prob, 4),
            red_win_probability=round(red_prob, 4),
            blue_strengths=self._strengths(blue_attrs) + blue_player_notes[:2] + blue_form_notes[:1],
            red_strengths=self._strengths(red_attrs) + red_player_notes[:2] + red_form_notes[:1],
            blue_weaknesses=self._weaknesses(blue_attrs),
            red_weaknesses=self._weaknesses(red_attrs),
            matchup_notes=matchup_notes,
        )
