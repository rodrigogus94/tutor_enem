"""Métricas da avaliação do motor, sem dependências externas."""
from __future__ import annotations

import math
import statistics
from typing import Sequence

_EPS = 1e-6


def auc(scores: Sequence[float], labels: Sequence[int]) -> float:
    """Área sob a curva ROC pela estatística de Mann-Whitney (empates valem meio)."""
    pos = sum(1 for y in labels if y)
    neg = len(labels) - pos
    if pos == 0 or neg == 0:
        raise ValueError("AUC exige exemplos das duas classes")
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    rank_sum_pos = sum(r for r, y in zip(ranks, labels) if y)
    return (rank_sum_pos - pos * (pos + 1) / 2.0) / (pos * neg)


def log_loss(probs: Sequence[float], labels: Sequence[int]) -> float:
    total = 0.0
    for p, y in zip(probs, labels):
        p = min(1.0 - _EPS, max(_EPS, p))
        total += -math.log(p if y else 1.0 - p)
    return total / len(labels)


def brier(probs: Sequence[float], labels: Sequence[int]) -> float:
    return sum((p - (1 if y else 0)) ** 2 for p, y in zip(probs, labels)) / len(labels)


def summarize(values: Sequence[float]) -> dict:
    """Média, mediana e intervalo de confiança de 95% (aproximação normal)."""
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "median": None, "ci95_low": None, "ci95_high": None}
    mean = statistics.fmean(values)
    half = 1.96 * statistics.stdev(values) / math.sqrt(n) if n > 1 else 0.0
    return {
        "n": n, "mean": mean, "median": statistics.median(values),
        "ci95_low": mean - half, "ci95_high": mean + half,
    }
