"""Gera a comparação oficial do motor: JSON e tabelas em eval/results/.

Uso:  python -m eval.run_comparison
Calibração com a semente 1; avaliação com a semente 2026 (distintas).
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from eval import calibrate, simulator

OUT = Path(__file__).resolve().parent / "results"
EVAL_SEED, N_STUDENTS, HORIZON = 2026, 300, 60

SYSTEMS = [
    ("adaptativo", "Motor (Elo + BKT, limiar 0,85 do prompt)"),
    ("adaptativo_limiar_0_80", "Motor com limiar de domínio 0,80 (calibrado)"),
    ("adaptativo_so_bkt", "Ablation: motor só com BKT (sem confirmação do Elo)"),
    ("adaptativo_so_elo", "Ablation: motor só com Elo (sem BKT)"),
    ("regra_por_nivel", "Regra por nível (3 níveis, 3 acertos sobem, 2 erros descem)"),
]


def fmt(x, nd=2):
    return "n/d" if x is None else f"{x:.{nd}f}"


def tables(results: dict) -> str:
    lines = []
    for learning, res in results.items():
        p = res["parametros"]
        lines.append(f"### Aprendizagem `{learning}` ({p['n_alunos']} alunos, {p['horizonte_questoes']} questões, semente {p['semente']})\n")
        lines.append("| Sistema | Declarou domínio | Questões até declarar (mediana) | Precisão da declaração | Revocação | Defasagem vs domínio real (mediana) | Brier do domínio |")
        lines.append("|---|---|---|---|---|---|---|")
        for key, label in SYSTEMS:
            m = res["politicas"][key]
            lines.append(
                f"| {label} | {fmt(m['taxa_declarou'])} | {fmt(m['tentativas_ate_declarar']['median'], 0)} | "
                f"{fmt(m['precisao_declaracao'])} | {fmt(m['revocacao_declaracao'])} | "
                f"{fmt(m['defasagem_vs_dominio_real']['median'], 0)} | {fmt(m['brier_dominio'], 3)} |"
            )
        lines.append("")
        lines.append("Previsão da próxima resposta (AUC maior é melhor; log-loss menor é melhor). "
                     "**Servida** = o item que o sistema escolheu; **sonda** = itens aleatórios, sem viés de seleção.\n")
        lines.append("| Sistema | Preditor | AUC servida | Log-loss servida | AUC sonda | Log-loss sonda |")
        lines.append("|---|---|---|---|---|---|")
        for key, label in SYSTEMS:
            m = res["politicas"][key]
            for pred, v in m["previsao"].items():
                s = m["previsao_sonda"][pred]
                lines.append(f"| {label.split(' (')[0]} | {pred} | {fmt(v['auc'], 3)} | {fmt(v['log_loss'], 3)} | {fmt(s['auc'], 3)} | {fmt(s['log_loss'], 3)} |")
        lines.append("")
        e = res["politicas"]["adaptativo"].get("erro_rating_elo_pontos")
        if e:
            lines.append(f"Erro do rating Elo do aluno contra o verdadeiro: RMSE {e['rmse']:.0f} pontos, viés {e['vies']:+.0f}.\n")
    return "\n".join(lines)


def main() -> None:
    base = simulator.default_thresholds()
    thr80 = replace(base, politica=replace(base.politica, limiar_dominio=0.80))
    results = {}
    for learning in simulator.LEARNING_MODELS:
        results[learning] = simulator.run_comparison(
            n_students=N_STUDENTS, horizon=HORIZON, seed=EVAL_SEED, learning=learning,
            adaptive_variants={"adaptativo_limiar_0_80": thr80}, include_ablation=True,
        )
    calibration = {
        "semente_calibracao": 1,
        "bkt_e_k": calibrate.calibrate_bkt(seed=1, n_students=100, horizon=HORIZON),
        "limiar_dominio": calibrate.threshold_tradeoff(seed=1, n_students=150, horizon=HORIZON),
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "comparacao-motor.json").write_text(
        json.dumps({"avaliacao": results, "calibracao": calibration}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (OUT / "comparacao-motor.md").write_text(
        "# Comparação do motor com a regra por nível (gerado por `python -m eval.run_comparison`)\n\n"
        + tables(results), encoding="utf-8")
    print((OUT / "comparacao-motor.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
