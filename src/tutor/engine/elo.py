"""Elo por habilidade: probabilidade de acerto, atualização e seleção de itens.

P(acerto) = 1 / (1 + 10^((R_item - R_aluno) / 400))
R_aluno += K * (acerto - P);  R_item -= K_item * (acerto - P)
"""
from __future__ import annotations

import math
from typing import Iterable, Mapping

SCALE = 400.0
_LOGIT_TO_ELO = SCALE / math.log(10)  # 1 unidade de logit = ~173,7 pontos Elo


def expected(r_student: float, r_item: float) -> float:
    return 1.0 / (1.0 + 10.0 ** ((r_item - r_student) / SCALE))


def update(
    r_student: float, r_item: float, correct: bool, k_student: float, k_item: float
) -> tuple[float, float]:
    p = expected(r_student, r_item)
    surprise = (1.0 if correct else 0.0) - p
    return r_student + k_student * surprise, r_item - k_item * surprise


def item_rating_from_hit_rate(p: float) -> float:
    """Rating inicial a partir da taxa de acerto nacional: 1500 + 400*log10((1-p)/p)."""
    if not 0.0 < p < 1.0:
        raise ValueError("a taxa de acerto deve estar entre 0 e 1 (exclusive)")
    return 1500.0 + SCALE * math.log10((1.0 - p) / p)


def item_rating_from_irt_b(b: float) -> float:
    """Alternativa quando só há o parâmetro de dificuldade `b` do Inep (escala logit)."""
    return 1500.0 + _LOGIT_TO_ELO * b


def select_item(
    r_student: float,
    ratings: Mapping[int, float],
    band: tuple[float, float],
    exclude: Iterable[int] = (),
) -> int | None:
    """Escolhe o item cuja P(acerto) cai na faixa-alvo (ou a mais próxima dela).

    Desempate determinístico: mais perto do centro da faixa, depois menor id.
    """
    low, high = band
    center = (low + high) / 2.0
    skip = set(exclude)
    best: tuple[float, float, int] | None = None
    for item_id, rating in ratings.items():
        if item_id in skip:
            continue
        p = expected(r_student, rating)
        dist_band = max(low - p, p - high, 0.0)
        key = (dist_band, abs(p - center), item_id)
        if best is None or key < best:
            best = key
    return None if best is None else best[2]
