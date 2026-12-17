"""Testes da revisão espaçada (SM-2), da política de decisão e da configuração."""
from datetime import date, timedelta
from pathlib import Path

import pytest

from tutor.config import ConfigError, load_thresholds
from tutor.engine import policy
from tutor.engine.spaced import SM2, ReviewState, Scheduler

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
TODAY = date(2026, 12, 17)


# ---------- SM-2 ----------
def test_sm2_implements_the_scheduler_interface():
    assert isinstance(SM2(), Scheduler)


def test_sm2_new_error_is_reviewed_tomorrow():
    s = SM2().schedule(ReviewState.new(), correct=False, today=TODAY)
    assert s.interval == 1 and s.repetitions == 0 and s.due == TODAY + timedelta(days=1)


def test_sm2_intervals_grow_after_each_success():
    sm2, s = SM2(), ReviewState.new()
    seen = []
    for _ in range(5):
        s = sm2.schedule(s, correct=True, today=TODAY)
        seen.append(s.interval)
    assert seen[0] == 1 and seen[1] == 6
    assert all(b > a for a, b in zip(seen, seen[1:]))
    assert seen[2] == round(6 * s_ease_after(2))


def s_ease_after(n):
    """Facilidade após n acertos com qualidade 4 (fórmula do SM-2)."""
    ef = 2.5
    for _ in range(n):
        ef = max(1.3, ef + (0.1 - (5 - 4) * (0.08 + (5 - 4) * 0.02)))
    return ef


def test_sm2_failure_resets_interval_but_keeps_item_in_queue():
    sm2, s = SM2(), ReviewState.new()
    for _ in range(3):
        s = sm2.schedule(s, correct=True, today=TODAY)
    assert s.interval > 6
    s = sm2.schedule(s, correct=False, today=TODAY)
    assert s.interval == 1 and s.repetitions == 0


def test_sm2_ease_never_below_minimum():
    sm2, s = SM2(), ReviewState.new()
    for _ in range(30):
        s = sm2.schedule(s, correct=False, today=TODAY)
    assert s.ease == pytest.approx(1.3)


def test_is_due():
    s = ReviewState(interval=3, ease=2.5, repetitions=2, due=TODAY)
    assert s.is_due(TODAY) and s.is_due(TODAY + timedelta(days=2))
    assert not s.is_due(TODAY - timedelta(days=1))


# ---------- política ----------
@pytest.fixture()
def thr():
    return load_thresholds(CONFIG)


def test_config_loads_values_from_file(thr):
    assert thr.politica.limiar_explicacao == 0.40
    assert thr.politica.limiar_dominio == 0.80
    assert thr.elo.faixa_alvo == (0.60, 0.70)
    assert thr.bkt.p_guess == 0.20


def test_config_rejects_missing_or_invalid(tmp_path):
    bad = tmp_path / "x.yaml"
    bad.write_text("elo: {rating_inicial: 1500}\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_thresholds(bad)
    inverted = (CONFIG.read_text(encoding="utf-8")
                .replace("limiar_explicacao: 0.40", "limiar_explicacao: 0.90"))
    bad.write_text(inverted, encoding="utf-8")
    with pytest.raises(ConfigError):  # explicação acima do domínio não faz sentido
        load_thresholds(bad)


@pytest.mark.parametrize(
    "p, expected",
    [(0.0, "explicar"), (0.39, "explicar"), (0.40, "reforcar"), (0.79, "reforcar"),
     (0.80, "avancar"), (1.0, "avancar")],
)
def test_stage_boundaries(thr, p, expected):
    assert policy.stage(p, thr.politica) == expected


def test_skill_without_prereqs_is_unlocked(thr):
    assert policy.is_unlocked("H1", {}, {}, thr.politica)


def test_skill_unlocks_only_when_all_prereqs_pass_threshold(thr):
    prereqs = {"H3": ["H1", "H2"]}
    assert not policy.is_unlocked("H3", prereqs, {"H1": 0.9, "H2": 0.69}, thr.politica)
    assert policy.is_unlocked("H3", prereqs, {"H1": 0.9, "H2": 0.70}, thr.politica)
    assert not policy.is_unlocked("H3", prereqs, {"H1": 0.9}, thr.politica)  # sem dados = não dominado


def test_unlocked_skills_lists_only_available_ones(thr):
    prereqs = {"H2": ["H1"], "H3": ["H2"]}
    assert policy.unlocked_skills(["H1", "H2", "H3"], prereqs, {"H1": 0.2}, thr.politica) == ["H1"]
    assert policy.unlocked_skills(["H1", "H2", "H3"], prereqs, {"H1": 0.9}, thr.politica) == ["H1", "H2"]


def test_target_band_gets_harder_after_mastery(thr):
    reinf = policy.target_band(0.5, thr)
    mastered = policy.target_band(0.9, thr)
    assert reinf == (0.60, 0.70)
    assert mastered[1] <= reinf[0]  # alvo de acerto menor = item mais difícil
