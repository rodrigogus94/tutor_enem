"""Testes do tutor adaptativo em memória (Elo + BKT + política)."""
from pathlib import Path

import pytest

from tutor.config import load_thresholds
from tutor.engine import elo
from tutor.engine.tutor import AdaptiveTutor

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"


@pytest.fixture()
def tutor():
    items = {  # id -> (habilidade, rating inicial do item)
        1: ("H1", 1300.0), 2: ("H1", 1400.0), 3: ("H1", 1500.0), 4: ("H1", 1600.0),
        5: ("H2", 1500.0), 6: ("H2", 1450.0),
    }
    return AdaptiveTutor(load_thresholds(CONFIG), items, prereqs={"H2": ["H1"]})


def test_starts_with_prior_and_only_unlocked_skills(tutor):
    assert tutor.p("H1") == pytest.approx(0.20)
    assert tutor.available_skills() == ["H1"]  # H2 depende de H1


def test_first_action_is_explanation_when_p_is_low(tutor):
    assert tutor.next_action("H1") == "explicar"


def test_next_item_respects_skill_and_never_repeats(tutor):
    seen = set()
    for _ in range(4):
        item = tutor.next_item("H1")
        assert item is not None and item not in seen and item in {1, 2, 3, 4}
        seen.add(item)
        tutor.answer(item, correct=True)
    assert tutor.next_item("H1") is None


def test_answers_update_elo_bkt_and_attempt_log(tutor):
    before_p, before_r = tutor.p("H1"), tutor.student_rating("H1")
    item = tutor.next_item("H1")
    tutor.answer(item, correct=True)
    assert tutor.p("H1") > before_p
    assert tutor.student_rating("H1") > before_r
    assert len(tutor.attempts) == 1 and tutor.attempts[0]["item"] == item


def test_wrong_answer_lowers_student_rating(tutor):
    r0 = tutor.student_rating("H1")
    tutor.answer(tutor.next_item("H1"), correct=False)
    assert tutor.student_rating("H1") < r0


def test_mastery_needs_both_bkt_and_elo_evidence(tutor):
    """Poucos acertos fazem o BKT passar do limiar de domínio rápido, mas isso não basta: o Elo
    precisa confirmar que o aluno vence o item típico da habilidade. Sem isso, um
    seletor que mantém o aluno em ~65% de acerto geraria 'domínio' falso."""
    dom = tutor.thr.politica.limiar_dominio
    assert "H2" not in tutor.available_skills()
    for _ in range(3):
        tutor.answer(tutor.next_item("H1"), correct=True)
        tutor.items_seen.clear()
    assert tutor.p("H1") >= dom                      # só o BKT já "dominou"
    assert tutor.mastery("H1") < dom                 # o Elo ainda não confirma
    assert tutor.next_action("H1") != "avancar"
    assert "H2" not in tutor.available_skills()

    for _ in range(80):                               # evidência contínua em itens difíceis
        item = tutor.next_item("H1")
        tutor.answer(item, correct=True)
        tutor.items_seen.clear()
        if tutor.mastery("H1") >= dom:
            break
    assert tutor.mastery("H1") >= dom
    assert tutor.next_action("H1") == "avancar"
    assert "H2" in tutor.available_skills()


def test_mastery_is_min_of_the_two_estimators(tutor):
    from tutor.engine import elo

    tutor.answer(tutor.next_item("H1"), correct=True)
    ref = tutor.reference_rating("H1")
    assert tutor.mastery("H1") == pytest.approx(
        min(tutor.p("H1"), elo.expected(tutor.student_rating("H1"), ref))
    )


def test_reference_rating_is_the_median_initial_item_rating(tutor):
    assert tutor.reference_rating("H1") == pytest.approx(1450.0)   # mediana de 1300..1600
    assert tutor.reference_rating("H2") == pytest.approx(1475.0)


def test_cannot_answer_locked_skill_item(tutor):
    with pytest.raises(ValueError):
        tutor.next_item("H2")


def test_prediction_of_next_answer_uses_elo(tutor):
    p_easy = tutor.predict(1)
    p_hard = tutor.predict(4)
    assert p_easy > p_hard


def test_elo_gate_can_be_disabled_for_ablation():
    items = {1: ("H1", 1500.0), 2: ("H1", 1500.0)}
    plain = AdaptiveTutor(load_thresholds(CONFIG), items, elo_gate=False)
    gated = AdaptiveTutor(load_thresholds(CONFIG), items)
    for t in (plain, gated):
        t.answer(1, True)
        t.items_seen.clear()
        t.answer(2, True)
    assert plain.mastery("H1") == pytest.approx(plain.p("H1"))
    assert gated.mastery("H1") < plain.mastery("H1")


def test_tutor_can_start_from_saved_state():
    items = {1: ("H1", 1400.0), 2: ("H1", 1500.0), 3: ("H1", 1600.0)}
    t = AdaptiveTutor(load_thresholds(CONFIG), items, initial_p={"H1": 0.6},
                      initial_rating={"H1": 1560.0}, seen={2})
    assert t.p("H1") == pytest.approx(0.6) and t.student_rating("H1") == pytest.approx(1560.0)
    assert 2 not in {t.next_item("H1")}
    assert t.items_seen == {2}


def test_tutor_can_start_from_saved_item_ratings():
    items = {1: ("H1", 1400.0), 2: ("H1", 1500.0)}
    t = AdaptiveTutor(load_thresholds(CONFIG), items)
    assert t.item_rating(1) == 1400.0


def test_elo_only_ablation_ignores_the_bkt():
    items = {1: ("H1", 1400.0), 2: ("H1", 1500.0), 3: ("H1", 1600.0)}
    full = AdaptiveTutor(load_thresholds(CONFIG), items)
    elo_only = AdaptiveTutor(load_thresholds(CONFIG), items, use_bkt=False)
    for t in (full, elo_only):
        for _ in range(3):
            t.answer(t.next_item("H1"), correct=True)
            t.items_seen.clear()
    assert elo_only.p("H1") == pytest.approx(full.p("H1"))          # o BKT segue sendo atualizado
    assert elo_only.mastery("H1") == pytest.approx(elo.expected(elo_only.student_rating("H1"), elo_only.reference_rating("H1")))
    assert full.mastery("H1") <= min(full.p("H1"), elo_only.mastery("H1")) + 1e-9
