"""Calibração dos parâmetros do BKT no simulador.

O prompt marca os valores iniciais do BKT como "a calibrar". Aqui escolhemos os
parâmetros que melhor acompanham o domínio verdadeiro (menor erro de Brier do
domínio estimado) em alunos simulados, com uma semente DIFERENTE da avaliação, para
não ajustar e medir nos mesmos dados.

Limite honesto: calibrar no simulador ajusta o motor às suposições do simulador.
Com alunos reais, os parâmetros devem ser recalibrados.
"""
from __future__ import annotations

import itertools
from dataclasses import replace

from eval import simulator
from tutor.engine import bkt

# p_guess fica em 0,20: são 5 alternativas, é um fato da prova e não um parâmetro livre.
GRID = {
    "p_init": (0.10, 0.20),
    "p_learn": (0.03, 0.08, 0.15),
    "p_slip": (0.05, 0.10),
    "k_aluno": (32, 48, 64, 96),
}
FIXED_GUESS = 0.20


def thresholds_for(values: dict):
    """Limiares do projeto com BKT e K do Elo trocados pelos valores da grade."""
    base = simulator.default_thresholds()
    params = bkt.Params(values["p_init"], values["p_learn"], values["p_slip"], FIXED_GUESS)
    return replace(base, bkt=params, elo=replace(base.elo, k_aluno=float(values["k_aluno"])))


def calibrate_bkt(seed: int = 1, n_students: int = 100, horizon: int = 60) -> dict:
    rows = []
    for values in itertools.product(*GRID.values()):
        thr = thresholds_for(dict(zip(GRID, values)))
        briers, precisions, lags = [], [], []
        for learning in simulator.LEARNING_MODELS:
            r = simulator.run_comparison(
                n_students=n_students, horizon=horizon, seed=seed, learning=learning,
                adaptive_variants={"v": thr}, only=("v",),
            )["politicas"]["v"]
            briers.append(r["brier_dominio"])
            precisions.append(r["precisao_declaracao"])
            lags.append(r["defasagem_vs_dominio_real"]["median"])
        rows.append({
            **dict(zip(GRID, values)),
            "brier": sum(briers) / len(briers),
            "precisao": None if None in precisions else sum(precisions) / len(precisions),
            "defasagem_mediana": None if None in lags else sum(lags) / len(lags),
        })
    rows.sort(key=lambda r: r["brier"])
    return {"semente_calibracao": seed, "melhor": rows[0], "top5": rows[:5], "n_combinacoes": len(rows)}


def f1(precision: float | None, recall: float | None) -> float:
    if not precision or not recall:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def threshold_tradeoff(seed: int = 1, n_students: int = 150, horizon: int = 60,
                       values: tuple[float, ...] = (0.60, 0.65, 0.70, 0.75, 0.80, 0.85)) -> list[dict]:
    """Varre o limiar de domínio: declarar cedo erra mais; declarar tarde demora."""
    base = simulator.default_thresholds()
    rows = []
    for v in values:
        thr = replace(base, politica=replace(base.politica, limiar_dominio=v))
        prec, rec, lag = [], [], []
        for learning in simulator.LEARNING_MODELS:
            r = simulator.run_comparison(
                n_students=n_students, horizon=horizon, seed=seed, learning=learning,
                adaptive_variants={"v": thr}, only=("v",),
            )["politicas"]["v"]
            prec.append(r["precisao_declaracao"])
            rec.append(r["revocacao_declaracao"])
            lag.append(r["defasagem_vs_dominio_real"]["median"])
        precision = None if None in prec else sum(prec) / len(prec)
        recall = None if None in rec else sum(rec) / len(rec)
        rows.append({
            "limiar_dominio": v, "precisao": precision, "revocacao": recall,
            "f1": f1(precision, recall),
            "defasagem_mediana": None if None in lag else sum(lag) / len(lag),
        })
    return rows
