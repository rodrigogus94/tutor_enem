"""Testes das métricas e do simulador de alunos (eval/)."""
import math

import pytest

from eval import metrics, simulator


# ---------- métricas ----------
def test_auc_perfect_inverted_and_tied():
    assert metrics.auc([0.9, 0.8, 0.3, 0.2], [1, 1, 0, 0]) == 1.0
    assert metrics.auc([0.2, 0.3, 0.8, 0.9], [1, 1, 0, 0]) == 0.0
    assert metrics.auc([0.5, 0.5, 0.5, 0.5], [1, 0, 1, 0]) == 0.5


def test_auc_needs_both_classes():
    with pytest.raises(ValueError):
        metrics.auc([0.1, 0.2], [1, 1])


def test_log_loss_and_brier():
    assert metrics.log_loss([0.8], [1]) == pytest.approx(-math.log(0.8))
    assert metrics.log_loss([0.8, 0.8], [1, 0]) == pytest.approx((-math.log(0.8) - math.log(0.2)) / 2)
    assert math.isfinite(metrics.log_loss([0.0, 1.0], [1, 0]))  # recorta para evitar infinito
    assert metrics.brier([0.9, 0.1], [1, 0]) == pytest.approx(0.01)


def test_summary_has_mean_and_ci():
    s = metrics.summarize([1.0, 2.0, 3.0, 4.0])
    assert s["mean"] == pytest.approx(2.5) and s["median"] == pytest.approx(2.5)
    assert s["ci95_low"] < 2.5 < s["ci95_high"] and s["n"] == 4


# ---------- aluno simulado ----------
def test_true_probability_is_bounded_and_monotonic():
    m = simulator.Truth(guess=0.2, slip=0.05)
    lo = m.p_correct(theta=-9, b=0)
    hi = m.p_correct(theta=9, b=0)
    assert lo == pytest.approx(0.2, abs=1e-3) and hi == pytest.approx(0.95, abs=1e-3)
    assert m.p_correct(0.5, 0) > m.p_correct(0.0, 0) > m.p_correct(-0.5, 0)
    assert m.p_correct(0, -1) > m.p_correct(0, 1)  # item mais fácil


def test_mastery_threshold_matches_definition():
    m = simulator.Truth(guess=0.2, slip=0.05)
    b_ref = 0.3
    theta = m.mastery_theta(b_ref, target=0.85)
    assert m.p_correct(theta, b_ref) == pytest.approx(0.85)
    assert m.is_mastered(theta + 0.01, b_ref) and not m.is_mastered(theta - 0.01, b_ref)


def test_learning_models():
    uni = simulator.learning_gain("uniforme", theta=0.0, b=1.0)
    assert uni == simulator.learning_gain("uniforme", theta=2.0, b=-1.0) > 0
    near = simulator.learning_gain("zpd", theta=0.0, b=0.1)
    far = simulator.learning_gain("zpd", theta=0.0, b=3.0)
    assert near > far > 0
    with pytest.raises(ValueError):
        simulator.learning_gain("inexistente", 0, 0)


# ---------- comparação ----------
def test_comparison_is_deterministic_and_complete():
    a = simulator.run_comparison(n_students=25, horizon=40, seed=7, learning="zpd")
    b = simulator.run_comparison(n_students=25, horizon=40, seed=7, learning="zpd")
    assert a == b
    assert set(a["politicas"]) == {"adaptativo", "regra_por_nivel"}
    for pol in a["politicas"].values():
        for key in ("tentativas_ate_declarar", "taxa_declarou", "precisao_declaracao",
                    "defasagem_vs_dominio_real", "brier_dominio", "previsao"):
            assert key in pol, key
    assert "adaptativo" in a["politicas"] and "elo" in a["politicas"]["adaptativo"]["previsao"]
    assert "bkt" in a["politicas"]["adaptativo"]["previsao"]
    assert "acerto_por_nivel" in a["politicas"]["regra_por_nivel"]["previsao"]
    assert a["parametros"]["n_alunos"] == 25


def test_different_seeds_give_different_results():
    a = simulator.run_comparison(n_students=25, horizon=40, seed=1, learning="uniforme")
    b = simulator.run_comparison(n_students=25, horizon=40, seed=2, learning="uniforme")
    assert a != b


def test_policies_never_repeat_an_item():
    cfg = simulator.default_thresholds()
    bank = simulator.make_bank(n_items=60, seed=3)
    for make in (simulator.AdaptivePolicy, simulator.LevelRulePolicy):
        pol = make(bank, cfg, seed=3)
        seen = []
        for _ in range(50):
            item = pol.choose()
            assert item not in seen
            seen.append(item)
            pol.observe(item, correct=bool(len(seen) % 2))


def test_probe_metrics_are_reported_and_fair_for_every_predictor():
    r = simulator.run_comparison(n_students=20, horizon=30, seed=5, learning="uniforme")
    for pol in r["politicas"].values():
        assert pol["previsao_sonda"].keys() == pol["previsao"].keys()
        for m in pol["previsao_sonda"].values():
            assert 0.0 <= m["auc"] <= 1.0 and m["log_loss"] > 0


def test_variants_and_only_filter():
    from tutor.engine import bkt

    thr = simulator.with_bkt(simulator.default_thresholds(), bkt.Params(0.1, 0.03, 0.1, 0.2))
    r = simulator.run_comparison(n_students=15, horizon=20, seed=5, learning="zpd",
                                 adaptive_variants={"adaptativo_calibrado": thr},
                                 only=("adaptativo", "adaptativo_calibrado"))
    assert set(r["politicas"]) == {"adaptativo", "adaptativo_calibrado"}
    # BKT mais cauteloso declara domínio mais tarde que os valores iniciais
    a = r["politicas"]["adaptativo"]["tentativas_ate_declarar"]["median"]
    b = r["politicas"]["adaptativo_calibrado"]["tentativas_ate_declarar"]["median"]
    assert b is None or a is None or b > a


def test_probes_do_not_change_the_student_trajectory():
    """Medir não pode interferir: com ou sem sondas, a trajetória é a mesma."""
    import random

    cfg = simulator.default_thresholds()
    bank = simulator.make_bank(60, seed=9)
    truth = simulator.Truth()
    b_ref = sorted(b["b_true"] for b in bank)[30]

    def run(probes):
        old = simulator.PROBES_PER_STEP
        simulator.PROBES_PER_STEP = probes
        try:
            pol = simulator.AdaptivePolicy(bank, cfg, seed=1)
            rec = simulator._run_student(pol, truth, bank, -0.5, 25, "zpd",
                                         random.Random("r"), b_ref, random.Random("s"))
            return rec["labels"], rec["mastery_est"]
        finally:
            simulator.PROBES_PER_STEP = old

    assert run(0) == run(3)


def test_ablation_without_elo_gate_declares_mastery_too_early():
    """O motivo do portão do Elo, em números: sem ele o domínio sai falso."""
    r = simulator.run_comparison(n_students=60, horizon=60, seed=11, learning="uniforme",
                                 include_ablation=True, only=("adaptativo", "adaptativo_so_bkt"))
    so_bkt = r["politicas"]["adaptativo_so_bkt"]
    com = r["politicas"]["adaptativo"]
    assert so_bkt["tentativas_ate_declarar"]["median"] < com["tentativas_ate_declarar"]["median"]         if com["tentativas_ate_declarar"]["median"] else True
    assert so_bkt["precisao_declaracao"] < 0.5
    assert com["precisao_declaracao"] is None or com["precisao_declaracao"] > 0.9
