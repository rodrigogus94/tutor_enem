"""Tutor adaptativo em memória: junta Elo, BKT e política.

É a parte pedagógica determinística do orquestrador (nunca um LLM). A gravação no
banco (student_skill, attempts) fica a cargo da camada de sessão.
"""
from __future__ import annotations

import statistics
from typing import Iterable, Mapping, Sequence

from tutor.config import Thresholds
from tutor.engine import bkt, elo, policy


class AdaptiveTutor:
    def __init__(
        self,
        thresholds: Thresholds,
        items: Mapping[int, tuple[str, float]],
        prereqs: Mapping[str, Sequence[str]] | None = None,
        elo_gate: bool = True,
        use_bkt: bool = True,
        initial_p: Mapping[str, float] | None = None,
        initial_rating: Mapping[str, float] | None = None,
        seen: Iterable[int] = (),
        general_weight: float | None = None,
        shrink: float | None = None,
        initial_general: float | None = None,
        initial_deviation: Mapping[str, float] | None = None,
    ) -> None:
        """`items`: {id: (habilidade, rating inicial do item)}.

        `use_bkt=False` ignora o BKT (domínio = só Elo); `elo_gate=False` desliga a confirmação do Elo (usa só o BKT); existe para o
        ablation e para demonstrar por que o portão é necessário.

        Habilidade compartilhada: o rating do aluno em uma habilidade é `geral + desvio`. Cada
        resposta divide o passo do Elo: a fração `general_weight` vai para o geral (vale para todas as
        habilidades) e o resto para o desvio da habilidade, que ainda é puxado para 0 por `shrink` a cada
        resposta. Com `general_weight=0` o comportamento é o de uma habilidade independente da outra
        (como antes). Os padrões vêm de `elo.peso_habilidade_geral` e `elo.encolhimento_habilidade`.

        `initial_p`, `initial_rating` e `seen` retomam o estado salvo de um aluno; os
        ratings salvos dos itens entram direto em `items`."""
        self.elo_gate = elo_gate
        self.use_bkt = use_bkt
        self.thr = thresholds
        self.prereqs = dict(prereqs or {})
        self._skill_of = {i: s for i, (s, _) in items.items()}
        self._item_rating = {i: r for i, (_, r) in items.items()}
        self.skills: list[str] = list(dict.fromkeys(s for s, _ in items.values()))
        self._ref = {  # item "típico" da habilidade: mediana dos ratings iniciais
            s: statistics.median(r for i, (sk, r) in items.items() if sk == s) for s in self.skills
        }
        self._p = {s: (initial_p or {}).get(s, thresholds.bkt.p_init) for s in self.skills}
        self.w = thresholds.elo.peso_habilidade_geral if general_weight is None else general_weight
        self.shrink = thresholds.elo.encolhimento_habilidade if shrink is None else shrink
        if not 0.0 <= self.w <= 1.0 or not 0.0 <= self.shrink < 1.0:
            raise ValueError("general_weight deve estar em [0, 1] e shrink em [0, 1)")
        self._g = thresholds.elo.rating_inicial if initial_general is None else initial_general
        if initial_deviation is not None:
            self._d = {s: initial_deviation.get(s, 0.0) for s in self.skills}
        else:   # compatível com o estado antigo: rating absoluto por habilidade
            self._d = {s: (initial_rating or {}).get(s, self._g) - self._g for s in self.skills}
        self.items_seen: set[int] = set(seen)
        self.attempts: list[dict] = []

    # --- estado ---
    def p(self, skill: str) -> float:
        return self._p[skill]

    def student_rating(self, skill: str) -> float:
        return self._g + self._d[skill]

    def general_rating(self) -> float:
        return self._g

    def skill_deviation(self, skill: str) -> float:
        return self._d[skill]

    def item_rating(self, item: int) -> float:
        return self._item_rating[item]

    def reference_rating(self, skill: str) -> float:
        return self._ref[skill]

    def mastery(self, skill: str) -> float:
        """Domínio efetivo = o menor entre o BKT e a P(acerto) do Elo no item de referência.

        O BKT ignora a dificuldade dos itens; como o seletor mantém o aluno em ~65% de
        acerto, só o BKT leria isso como domínio. O Elo leva a dificuldade em conta e
        funciona como segunda confirmação."""
        if not self.use_bkt:                       # ablation: só o Elo
            return elo.expected(self.student_rating(skill), self._ref[skill])
        if not self.elo_gate:
            return self._p[skill]
        return min(self._p[skill], elo.expected(self.student_rating(skill), self._ref[skill]))

    def available_skills(self) -> list[str]:
        mastery = {s: self.mastery(s) for s in self.skills}
        return policy.unlocked_skills(self.skills, self.prereqs, mastery, self.thr.politica)

    # --- decisões ---
    def next_action(self, skill: str) -> str:
        return policy.stage(self.mastery(skill), self.thr.politica)

    def next_item(self, skill: str) -> int | None:
        if skill not in self.available_skills():
            raise ValueError(f"habilidade bloqueada por pré-requisitos: {skill}")
        pool = {i: r for i, r in self._item_rating.items() if self._skill_of[i] == skill}
        band = policy.target_band(self.mastery(skill), self.thr)
        return elo.select_item(self.student_rating(skill), pool, band, exclude=self.items_seen)

    def predict(self, item: int) -> float:
        """P(acerto) estimada pelo Elo, antes de o aluno responder."""
        return elo.expected(self.student_rating(self._skill_of[item]), self._item_rating[item])

    # --- aprendizado ---
    def answer(self, item: int, correct: bool) -> None:
        skill = self._skill_of[item]
        p_before, r_before = self._p[skill], self.student_rating(skill)
        pred = self.predict(item)
        new_r, self._item_rating[item] = elo.update(
            r_before, self._item_rating[item], correct,
            self.thr.elo.k_aluno, self.thr.elo.k_item,
        )
        step = new_r - r_before                       # passo total do Elo, dividido entre geral e habilidade
        self._g += self.w * step
        self._d[skill] = (self._d[skill] + (1.0 - self.w) * step) * (1.0 - self.shrink)
        self._p[skill] = bkt.update(p_before, correct, self.thr.bkt)
        self.items_seen.add(item)
        self.attempts.append({
            "item": item, "skill": skill, "correct": correct, "predicted": pred,
            "p_before": p_before, "p_after": self._p[skill],
            "rating_before": r_before, "rating_after": self.student_rating(skill),
        })
