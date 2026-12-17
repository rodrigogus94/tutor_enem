"""Bayesian Knowledge Tracing (BKT) por habilidade.

Acertou: p_post = p(1-slip) / (p(1-slip) + (1-p) guess)
Errou:   p_post = p slip / (p slip + (1-p)(1-guess))
Depois:  p = p_post + (1 - p_post) * learn
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Params:
    p_init: float
    p_learn: float
    p_slip: float
    p_guess: float

    def __post_init__(self) -> None:
        for name in ("p_init", "p_learn", "p_slip", "p_guess"):
            v = getattr(self, name)
            if not 0.0 <= v <= 1.0:
                raise ValueError(f"{name} deve estar entre 0 e 1, veio {v}")
        if self.p_slip + self.p_guess >= 1.0:
            raise ValueError("p_slip + p_guess deve ser menor que 1 (modelo identificável)")


def update(p: float, correct: bool, params: Params) -> float:
    s, g = params.p_slip, params.p_guess
    if correct:
        num, den = p * (1.0 - s), p * (1.0 - s) + (1.0 - p) * g
    else:
        num, den = p * s, p * s + (1.0 - p) * (1.0 - g)
    post = num / den
    return post + (1.0 - post) * params.p_learn


def predict_correct(p: float, params: Params) -> float:
    """P(acertar o próximo item) = p(1-slip) + (1-p) guess."""
    return p * (1.0 - params.p_slip) + (1.0 - p) * params.p_guess
