"""Habilidade compartilhada: rating do aluno = geral + desvio por habilidade."""
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from tutor import db
from tutor.config import load_thresholds
from tutor.engine import elo
from tutor.engine.tutor import AdaptiveTutor
from tutor.session import StudySession

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
ITEMS = {1: ("A", 1500.0), 2: ("A", 1600.0), 3: ("B", 1500.0), 4: ("B", 1700.0), 5: ("A", 1400.0)}


def make(**kw):
    return AdaptiveTutor(load_thresholds(CONFIG), ITEMS, **kw)


def test_config_adopts_the_calibrated_weight():
    assert load_thresholds(CONFIG).elo.peso_habilidade_geral == 0.25


def test_zero_weight_is_exactly_the_independent_model():
    t = make(general_weight=0.0)
    r = 1500.0
    for item, ok in ((1, True), (2, False), (5, True)):
        r, _ = elo.update(r, t.item_rating(item), ok, 32.0, 4.0)
        t.answer(item, ok)
    assert t.student_rating("A") == pytest.approx(r) and t.student_rating("B") == 1500.0
    assert t.general_rating() == 1500.0


def test_a_result_in_one_skill_moves_the_other_skills_by_the_general_share():
    t = make(general_weight=0.25)
    before = t.student_rating("B")
    step_expected = 32.0 * (1.0 - elo.expected(1500.0, 1500.0))
    t.answer(1, True)
    assert t.student_rating("B") - before == pytest.approx(0.25 * step_expected)
    assert t.student_rating("A") - 1500.0 == pytest.approx(step_expected)      # o passo total do Elo não muda
    assert t.skill_deviation("B") == 0.0 and t.skill_deviation("A") == pytest.approx(0.75 * step_expected)


def test_first_item_of_a_new_skill_is_harder_for_a_student_who_already_succeeded_elsewhere():
    shared, independent = make(general_weight=0.5), make(general_weight=0.0)
    for t in (shared, independent):
        for item in (1, 5):
            t.answer(item, True)
    assert shared.student_rating("B") > independent.student_rating("B") == 1500.0
    assert independent.next_item("B") == 3 and shared.next_item("B") in (3, 4)


def test_shrink_pulls_the_skill_deviation_toward_zero():
    plain, shrunk = make(general_weight=0.0, shrink=0.0), make(general_weight=0.0, shrink=0.2)
    for t in (plain, shrunk):
        t.answer(1, True)
    assert abs(shrunk.skill_deviation("A")) < abs(plain.skill_deviation("A"))


@pytest.mark.parametrize("kw", [{"general_weight": -0.1}, {"general_weight": 1.1}, {"shrink": 1.0}, {"shrink": -0.1}])
def test_invalid_parameters_are_rejected(kw):
    with pytest.raises(ValueError):
        make(**kw)


def test_legacy_absolute_ratings_are_still_accepted():
    t = make(initial_rating={"A": 1620.0})
    assert t.student_rating("A") == 1620.0 and t.student_rating("B") == 1500.0


# ----------------------------------------------------------- persistência
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17", "file_hash": "a" * 64}


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    sid = db.add_source(c, SOURCE)
    n = 0
    for code in ("H1", "H2", "H3"):
        skill = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": code}, sid)
        for k in range(8):
            n += 1
            db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": n, "enunciado": f"q{n}",
                            "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABCDE"[k % 5],
                            "imagem_path": f"i{n}.png", "nu_param_b": -1.0 + 0.3 * k}, skill_id=skill, source_id=sid)
    c.commit()
    return c


def test_general_and_deviations_survive_a_new_session(conn):
    thr = load_thresholds(CONFIG)
    s = StudySession(conn, thr, today=date(2026, 12, 18))
    done = 0
    while done < 6:
        step = s.next_step()
        if step["tipo"] == "explicacao":
            continue
        gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
        s.answer(step["item_id"], gab)
        done += 1
    again = StudySession(conn, thr, today=date(2026, 12, 18))
    assert again.tutor.general_rating() == pytest.approx(s.tutor.general_rating())
    assert s.tutor.general_rating() > 1500.0
    for k in s.tutor.skills:
        assert again.tutor.student_rating(k) == pytest.approx(s.tutor.student_rating(k))
    assert conn.execute("SELECT valor FROM student_global WHERE chave='elo_geral'").fetchone()[0] == pytest.approx(s.tutor.general_rating())


def test_old_database_without_the_general_rating_is_migrated_once_and_keeps_ratings(conn):
    thr = load_thresholds(CONFIG)
    sid = {r["codigo"]: r["id"] for r in conn.execute("SELECT id, codigo FROM skills")}
    conn.execute("INSERT INTO student_skill (skill_id, p_domina, elo_aluno, ultima_pratica) VALUES (?,?,?,?)", (sid["H1"], 0.6, 1650.0, "2026-12-10"))
    conn.execute("INSERT INTO student_skill (skill_id, p_domina, elo_aluno, ultima_pratica) VALUES (?,?,?,?)", (sid["H2"], 0.3, 1450.0, "2026-12-10"))
    conn.commit()
    s = StudySession(conn, thr, today=date(2026, 12, 18))
    assert s.tutor.student_rating("MT-H1") == pytest.approx(1650.0) and s.tutor.student_rating("MT-H2") == pytest.approx(1450.0)
    assert conn.execute("SELECT valor FROM student_global").fetchone()[0] == 1500.0
    assert conn.execute("SELECT COUNT(*) FROM student_skill WHERE desvio_elo IS NULL").fetchone()[0] == 0
    # depois de uma resposta, o geral muda e o H2 (não tocado) segue o geral, sem saltos indevidos
    step = next(x for x in iter(lambda: s.next_step(), None) if x["tipo"] != "explicacao")
    gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
    s.answer(step["item_id"], gab)
    again = StudySession(conn, thr, today=date(2026, 12, 18))
    for k in s.tutor.skills:
        assert again.tutor.student_rating(k) == pytest.approx(s.tutor.student_rating(k))
