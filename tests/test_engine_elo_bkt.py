"""Testes do Elo e do BKT, com valores calculados à mão a partir das fórmulas do prompt."""
import math

import pytest

from tutor.engine import bkt, elo


# ---------- Elo ----------
def test_expected_is_half_when_equal():
    assert elo.expected(1500, 1500) == pytest.approx(0.5)


def test_expected_400_points_apart():
    # P = 1 / (1 + 10^((R_item - R_aluno)/400))
    assert elo.expected(1500, 1900) == pytest.approx(1 / 11)
    assert elo.expected(1900, 1500) == pytest.approx(10 / 11)


def test_update_moves_student_and_item_in_opposite_directions():
    r_s, r_i = elo.update(1500, 1500, correct=True, k_student=32, k_item=4)
    assert r_s == pytest.approx(1500 + 32 * 0.5)
    assert r_i == pytest.approx(1500 - 4 * 0.5)
    r_s, r_i = elo.update(1500, 1500, correct=False, k_student=32, k_item=4)
    assert r_s == pytest.approx(1500 - 16) and r_i == pytest.approx(1500 + 2)


def test_update_surprise_is_bigger_than_expected_result():
    gain_easy, _ = elo.update(1500, 1100, correct=True, k_student=32, k_item=4)
    gain_hard, _ = elo.update(1500, 1900, correct=True, k_student=32, k_item=4)
    assert (gain_hard - 1500) > (gain_easy - 1500)


def test_item_rating_from_hit_rate():
    assert elo.item_rating_from_hit_rate(0.5) == pytest.approx(1500)
    assert elo.item_rating_from_hit_rate(0.9) == pytest.approx(1500 + 400 * math.log10(0.1 / 0.9))
    assert elo.item_rating_from_hit_rate(0.2) > elo.item_rating_from_hit_rate(0.8)  # mais difícil
    for bad in (0, 1, -0.1, 1.2):
        with pytest.raises(ValueError):
            elo.item_rating_from_hit_rate(bad)


def test_item_rating_from_irt_b_is_monotonic_and_centered():
    assert elo.item_rating_from_irt_b(0.0) == pytest.approx(1500)
    assert elo.item_rating_from_irt_b(1.0) == pytest.approx(1500 + 400 / math.log(10))
    assert elo.item_rating_from_irt_b(-1.0) < elo.item_rating_from_irt_b(0.5)


def test_select_prefers_target_band_and_skips_seen():
    ratings = {1: 1100.0, 2: 1400.0, 3: 1500.0, 4: 1900.0}
    # P(aluno 1500): item1 .909, item2 .640, item3 .5, item4 .091
    assert elo.select_item(1500, ratings, band=(0.60, 0.70)) == 2
    assert elo.select_item(1500, ratings, band=(0.60, 0.70), exclude={2}) == 3  # mais próximo da faixa
    assert elo.select_item(1500, ratings, band=(0.60, 0.70), exclude={1, 2, 3, 4}) is None


def test_select_is_deterministic_on_ties():
    ratings = {10: 1400.0, 5: 1400.0}
    assert elo.select_item(1500, ratings, band=(0.60, 0.70)) == 5  # menor id vence o empate


# ---------- BKT ----------
PARAMS = bkt.Params(p_init=0.20, p_learn=0.15, p_slip=0.10, p_guess=0.20)


def test_bkt_correct_answer_worked_example():
    # posterior = .2*.9 / (.2*.9 + .8*.2) = .18/.34 ; depois + (1-post)*.15 = .6
    assert bkt.update(0.20, True, PARAMS) == pytest.approx(0.6)


def test_bkt_wrong_answer_worked_example():
    post = 0.2 * 0.1 / (0.2 * 0.1 + 0.8 * 0.8)
    assert bkt.update(0.20, False, PARAMS) == pytest.approx(post + (1 - post) * 0.15)


def test_bkt_correct_raises_and_wrong_lowers_relative_to_learning():
    p = 0.5
    assert bkt.update(p, True, PARAMS) > p
    assert bkt.update(p, False, PARAMS) < bkt.update(p, True, PARAMS)


def test_bkt_stays_in_unit_interval_and_converges_up():
    p = PARAMS.p_init
    for _ in range(40):
        p = bkt.update(p, True, PARAMS)
        assert 0.0 <= p <= 1.0
    assert p > 0.95


def test_bkt_predict_correct():
    # P(acerto) = p*(1-slip) + (1-p)*guess
    assert bkt.predict_correct(0.5, PARAMS) == pytest.approx(0.5 * 0.9 + 0.5 * 0.2)


def test_bkt_params_are_validated():
    with pytest.raises(ValueError):
        bkt.Params(p_init=1.2, p_learn=0.1, p_slip=0.1, p_guess=0.2)
    with pytest.raises(ValueError):
        bkt.Params(p_init=0.2, p_learn=0.1, p_slip=0.6, p_guess=0.6)  # slip + guess >= 1
