"""Simulador de vários assuntos: mede a resolução do domínio quando há poucas respostas por habilidade.

O simulador de uma habilidade (eval/simulator.py) dá 60 questões a cada aluno; o banco real tem ~9
por habilidade. Aqui cada aluno tem uma habilidade geral (theta_g) e um desvio por assunto
(theta_s = theta_g + e_s, e_s ~ N(0, sigma)), responde `horizonte` questões espalhadas por 30
assuntos (mesma prioridade da sessão, D13) e comparamos o motor com e sem habilidade compartilhada.

Métricas (todas medidas só com o que o sistema não viu: sondas e ranking):
- correlação de Spearman entre o domínio estimado e o verdadeiro, entre os assuntos;
- AUC e log-loss da previsão do Elo em itens sorteados de todos os assuntos (sondas);
- taxa de acerto nas 3 primeiras questões de cada assunto (a faixa-alvo é 60% a 70%).
Uso:  python -m eval.multiskill
"""
from __future__ import annotations

import json
import math
import random
import statistics
from dataclasses import replace
from pathlib import Path

from eval import metrics
from eval.simulator import Truth, default_thresholds, learning_gain, make_bank
from tutor.engine import elo
from tutor.engine.tutor import AdaptiveTutor

OUT = Path(__file__).resolve().parent / "results"
N_SKILLS, ITEMS_PER_SKILL = 30, 9
CHECKPOINTS = (70, 140, 250)


def spearman(xs: list[float], ys: list[float]) -> float | None:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    if statistics.pstdev(rx) == 0 or statistics.pstdev(ry) == 0:
        return None
    mx, my = statistics.mean(rx), statistics.mean(ry)
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / len(rx) / (statistics.pstdev(rx) * statistics.pstdev(ry))


def run_student(thr, bank, skill_of, seed: str, horizon: int, sigma: float, **tutor_kw) -> dict:
    rng = random.Random(f"{seed}-resp")
    probe_rng = random.Random(f"{seed}-sonda")
    truth = Truth()
    theta_g = random.Random(f"{seed}-theta").gauss(-0.8, 1.0)
    dev = random.Random(f"{seed}-dev")
    theta = {s: theta_g + dev.gauss(0.0, sigma) for s in range(N_SKILLS)}
    items = {b["id"]: (f"S{skill_of[b['id']]}", elo.item_rating_from_irt_b(b["b_known"])) for b in bank}
    tutor = AdaptiveTutor(thr, items, **tutor_kw)
    b_true = {b["id"]: b["b_true"] for b in bank}
    b_ref = {s: statistics.median(b_true[i] for i in b_true if skill_of[i] == s) for s in range(N_SKILLS)}
    practiced = {f"S{s}": 0 for s in range(N_SKILLS)}
    first3: list[int] = []
    probe_p, probe_y = [], []
    out = {"rank": {}, "rank_rating": {}}
    for k in range(1, horizon + 1):
        candidates = [s for s in tutor.skills if tutor.next_item(s) is not None]
        if not candidates:
            break
        skill = max(candidates, key=lambda s: ((1.0 - tutor.mastery(s)) / (1 + practiced[s]), -tutor.skills.index(s)))
        item = tutor.next_item(skill)
        sidx = skill_of[item]
        ok = rng.random() < truth.p_correct(theta[sidx], b_true[item])
        if practiced[skill] < 3:
            first3.append(int(ok))
        practiced[skill] += 1
        for _ in range(2):                       # sondas: itens sorteados, sem tocar no aluno nem no sistema
            probe = probe_rng.choice(bank)["id"]
            probe_p.append(tutor.predict(probe))
            probe_y.append(int(probe_rng.random() < truth.p_correct(theta[skill_of[probe]], b_true[probe])))
        tutor.answer(item, ok)
        theta[sidx] += learning_gain("uniforme", theta[sidx], b_true[item])
        if k in CHECKPOINTS:
            true_m = [truth.p_correct(theta[s], b_ref[s]) for s in range(N_SKILLS)]
            out["rank"][k] = spearman([tutor.mastery(f"S{s}") for s in range(N_SKILLS)], true_m)
            out["rank_rating"][k] = spearman([tutor.student_rating(f"S{s}") for s in range(N_SKILLS)], true_m)
    out["first3_hit"] = statistics.mean(first3) if first3 else None
    out["probe_auc"] = metrics.auc(probe_p, probe_y)
    out["probe_logloss"] = metrics.log_loss(probe_p, probe_y)
    return out


def evaluate(thr, *, n_students: int, seed: int, horizon: int = max(CHECKPOINTS), sigma: float = 0.6,
             **tutor_kw) -> dict:
    bank = make_bank(N_SKILLS * ITEMS_PER_SKILL, seed)
    skill_of = {b["id"]: b["id"] // ITEMS_PER_SKILL for b in bank}
    runs = [run_student(thr, bank, skill_of, f"{seed}-{s}", horizon, sigma, **tutor_kw) for s in range(n_students)]

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(statistics.mean(vals), 4) if vals else None
    return {
        "correlacao_dominio": {k: mean(r["rank"].get(k) for r in runs) for k in CHECKPOINTS},
        "correlacao_rating": {k: mean(r["rank_rating"].get(k) for r in runs) for k in CHECKPOINTS},
        "auc_sonda": mean(r["probe_auc"] for r in runs), "log_loss_sonda": mean(r["probe_logloss"] for r in runs),
        "acerto_nas_3_primeiras": mean(r["first3_hit"] for r in runs),
    }


def calibrate(thr, n_students: int = 60, seed: int = 1) -> list[dict]:
    rows = []
    for w in (0.0, 0.25, 0.5, 0.75):
        for shrink in (0.0, 0.02):
            res = evaluate(thr, n_students=n_students, seed=seed, general_weight=w, shrink=shrink)
            rows.append({"peso": w, "encolhimento": shrink, **res})
    return rows


CHOSEN = {"peso": 0.25, "encolhimento": 0.0}
EVAL_SEED, EVAL_N = 2026, 150


def render(result: dict) -> str:
    f = lambda v: "n/d" if v is None else f"{v:.3f}"
    lines = ["# Habilidade compartilhada: efeito medido em vários assuntos (gerado por `python -m eval.multiskill`)", "",
             f"{N_SKILLS} assuntos com {ITEMS_PER_SKILL} questões cada (como o banco real), alunos simulados com habilidade geral e desvio "
             "por assunto. Calibração na semente 1 (60 alunos); avaliação na semente "
             f"{EVAL_SEED} ({EVAL_N} alunos). **Alunos simulados, não reais.**", "",
             "## Calibração do peso (semente 1)", "",
             "| Peso do geral | Encolhimento | Correlação do domínio (70 resp.) | (140) | Log-loss das sondas | AUC das sondas | Acerto nas 3 primeiras |",
             "|---|---|---|---|---|---|---|"]
    for r in result["calibracao"]:
        c = r["correlacao_dominio"]
        lines.append(f"| {r['peso']} | {r['encolhimento']} | {f(c[70])} | {f(c[140])} | {f(r['log_loss_sonda'])} | {f(r['auc_sonda'])} | {f(r['acerto_nas_3_primeiras'])} |")
    lines += ["", f"Escolhido: peso {CHOSEN['peso']}, sem encolhimento (o encolhimento não ajudou).", "",
              "## Avaliação (semente de avaliação), por tamanho do desvio entre assuntos", "",
              "| Desvio entre assuntos (sigma) | Variante | Correlação do domínio com o verdadeiro (70 / 140 / 250 respostas) | Log-loss das sondas | AUC das sondas | Acerto nas 3 primeiras |",
              "|---|---|---|---|---|---|"]
    for row in result["avaliacao"]:
        for name in ("independente", "compartilhada"):
            r = row[name]
            c = r["correlacao_dominio"]
            lines.append(f"| {row['sigma']} | {name} | {f(c[70])} / {f(c[140])} / {f(c[250])} | {f(r['log_loss_sonda'])} | "
                         f"{f(r['auc_sonda'])} | {f(r['acerto_nas_3_primeiras'])} |")
    return chr(10).join(lines) + chr(10)


def main() -> None:
    thr = default_thresholds()
    result = {"calibracao": calibrate(thr), "avaliacao": []}
    for sigma in (0.3, 0.6, 1.0):
        result["avaliacao"].append({
            "sigma": sigma,
            "independente": evaluate(thr, n_students=EVAL_N, seed=EVAL_SEED, sigma=sigma, general_weight=0.0, shrink=0.0),
            "compartilhada": evaluate(thr, n_students=EVAL_N, seed=EVAL_SEED, sigma=sigma,
                                      general_weight=CHOSEN["peso"], shrink=CHOSEN["encolhimento"])})
    OUT.mkdir(exist_ok=True)
    (OUT / "multi-habilidade.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "multi-habilidade.md").write_text(render(result), encoding="utf-8")
    print(render(result))


if __name__ == "__main__":
    main()
