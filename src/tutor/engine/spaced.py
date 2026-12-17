"""Revisão espaçada atrás de uma interface (hoje SM-2; trocável por FSRS).

Todo erro entra no caderno de erros e volta em intervalos crescentes: cada acerto
na revisão aumenta o intervalo; um erro volta o item para amanhã.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ReviewState:
    interval: int       # dias até a próxima revisão
    ease: float         # fator de facilidade (SM-2)
    repetitions: int    # acertos seguidos
    due: date | None    # data da próxima revisão

    @classmethod
    def new(cls, ease: float = 2.5) -> "ReviewState":
        return cls(interval=0, ease=ease, repetitions=0, due=None)

    def is_due(self, today: date) -> bool:
        return self.due is not None and self.due <= today


@runtime_checkable
class Scheduler(Protocol):
    def schedule(self, state: ReviewState, correct: bool, today: date) -> ReviewState: ...


class SM2:
    """SM-2 (SuperMemo). Qualidade 4 para acerto e 1 para erro, por padrão."""

    def __init__(
        self, ease_min: float = 1.3, quality_correct: int = 4, quality_wrong: int = 1
    ) -> None:
        self.ease_min, self.q_ok, self.q_bad = ease_min, quality_correct, quality_wrong

    def schedule(self, state: ReviewState, correct: bool, today: date) -> ReviewState:
        q = self.q_ok if correct else self.q_bad
        if q >= 3:
            if state.repetitions == 0:
                interval = 1
            elif state.repetitions == 1:
                interval = 6
            else:
                interval = round(state.interval * state.ease)
            repetitions = state.repetitions + 1
        else:
            interval, repetitions = 1, 0
        ease = max(self.ease_min, state.ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
        return replace(
            state, interval=interval, ease=ease, repetitions=repetitions,
            due=today + timedelta(days=interval),
        )


def review_quota(total_due: int, per_day: int, fraction: float, fraction_max: float, days: int) -> int:
    """Quantas revisões cabem em um dia.

    Meta: `fraction` do dia. Se o atraso não couber nessa meta dentro do horizonte, a cota
    sobe o suficiente para zerá-lo em `days` dias, mas nunca passa do teto `fraction_max`.
    Sem este limite, quem erra muito passa o dia só revisando e nunca vê conteúdo novo.
    """
    target = math.ceil(fraction * per_day)
    ceiling = math.floor(fraction_max * per_day)
    needed = math.ceil(total_due / max(1, days))
    return min(ceiling, max(target, needed))
