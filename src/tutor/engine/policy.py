"""Política de decisão: determinística, com limiares vindos de config/limiares.yaml."""
from __future__ import annotations

from typing import Mapping, Sequence

from tutor.config import PoliticaCfg, Thresholds


def stage(p: float, cfg: PoliticaCfg) -> str:
    """p < explicação: 'explicar'; até o domínio: 'reforcar'; a partir dele: 'avancar'."""
    if p < cfg.limiar_explicacao:
        return "explicar"
    if p < cfg.limiar_dominio:
        return "reforcar"
    return "avancar"


def is_unlocked(
    skill: str, prereqs: Mapping[str, Sequence[str]], p_by_skill: Mapping[str, float],
    cfg: PoliticaCfg,
) -> bool:
    """Uma habilidade só destrava com todos os pré-requisitos acima do limiar.
    Pré-requisito sem dados conta como não dominado."""
    return all(p_by_skill.get(pre, 0.0) >= cfg.limiar_prerequisito for pre in prereqs.get(skill, ()))


def unlocked_skills(
    skills: Sequence[str], prereqs: Mapping[str, Sequence[str]],
    p_by_skill: Mapping[str, float], cfg: PoliticaCfg,
) -> list[str]:
    return [s for s in skills if is_unlocked(s, prereqs, p_by_skill, cfg)]


def target_band(p: float, thr: Thresholds) -> tuple[float, float]:
    """Faixa de P(acerto) desejada: itens mais difíceis só depois do domínio."""
    if p >= thr.politica.limiar_dominio:
        return thr.politica.faixa_alvo_dominada
    return thr.elo.faixa_alvo
