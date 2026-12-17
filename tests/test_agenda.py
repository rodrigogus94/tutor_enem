"""Testes da agenda dinâmica: limite de revisões, foco nas lacunas, replanejamento."""
import math
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from tutor import db
from tutor.agenda import build_plan, close_days, load_plan, replan
from tutor.config import ConfigError, load_thresholds
from tutor.engine.spaced import review_quota
from tutor.session import StudySession

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
TODAY = date(2026, 12, 17)
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17",
          "file_hash": "e" * 64}
SKILLS = ("H1", "H2", "H3", "H4", "H5")


@pytest.fixture()
def thr():
    return load_thresholds(CONFIG)


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    n = 0
    for code in SKILLS:
        skill_id = db.add_skill(
            c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": f"Habilidade {code}"}, sid)
        for k in range(30):
            n += 1
            db.add_item(
                c, {"area": "MT", "ano": 2023, "numero_questao": n, "enunciado": f"q{n}",
                    "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABCDE"[k % 5],
                    "imagem_path": f"images/{n}.png", "nu_param_b": -1.0 + 0.07 * k},
                skill_id=skill_id, source_id=sid)
    c.commit()
    return c


def add_reviews(conn, n, due):
    ids = [r[0] for r in conn.execute("SELECT id FROM items ORDER BY id LIMIT ?", (n,))]
    for i in ids:
        conn.execute("INSERT INTO review_queue (item_id, proxima_revisao, intervalo, facilidade, repeticoes)"
                     " VALUES (?,?,?,?,?)", (i, due.isoformat(), 1, 2.5, 0))
        # todo item do caderno de erros já foi respondido (e errado) antes
        conn.execute("INSERT INTO attempts (item_id, skill_id, marcada, acertou, contexto, criado_em)"
                     " SELECT id, skill_id, 'A', 0, 'sessao', '2026-12-10T10:00:00' FROM items WHERE id=?", (i,))
    conn.commit()
    return ids


def set_mastery(conn, p_by_skill):
    """Domínio por habilidade direto no banco (p do BKT e rating do aluno coerentes com p)."""
    for code, p in p_by_skill.items():
        sid = conn.execute("SELECT id FROM skills WHERE codigo=?", (code,)).fetchone()[0]
        rating = 1500 + 400 * math.log10(p / (1 - p)) + 0
        conn.execute("INSERT INTO student_skill (skill_id, p_domina, elo_aluno, ultima_pratica)"
                     " VALUES (?,?,?,?)", (sid, p, rating, TODAY.isoformat()))
    conn.commit()


# ---------------------------------------------------------------- cota
def test_review_quota_has_target_and_hard_ceiling():
    assert review_quota(0, 20, 0.30, 0.60, 7) == 6          # meta: 30% do dia
    assert review_quota(30, 20, 0.30, 0.60, 7) == 6         # cabe na meta
    assert review_quota(56, 20, 0.30, 0.60, 7) == 8         # sobe para zerar o atraso no horizonte
    assert review_quota(500, 20, 0.30, 0.60, 7) == 12       # teto duro de 60%


def test_agenda_config_is_validated(tmp_path):
    bad = tmp_path / "x.yaml"
    bad.write_text(CONFIG.read_text(encoding="utf-8").replace("fracao_max_revisao: 0.60",
                                                              "fracao_max_revisao: 0.10"), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_thresholds(bad)


# ---------------------------------------------------------------- plano
def test_plan_has_one_entry_per_day_within_daily_goal(conn, thr):
    plan = build_plan(conn, thr, TODAY)
    assert [d["data"] for d in plan["dias"]] == [(TODAY + timedelta(days=k)).isoformat() for k in range(7)]
    for d in plan["dias"]:
        assert d["questoes"] == thr.agenda.questoes_por_dia
        assert all(e["quantidade"] <= thr.agenda.max_por_habilidade_dia for e in d["entradas"]
                   if e["tipo"] != "explicacao")


def test_no_overdue_review_is_left_without_an_entry(conn, thr):
    """Critério do prompt: nenhuma revisão vencida fica de fora do plano (dentro do teto)."""
    ids = add_reviews(conn, 40, TODAY - timedelta(days=3))
    plan = build_plan(conn, thr, TODAY)
    planned = [i for d in plan["dias"] for i in d["revisoes"]]
    assert sorted(planned) == sorted(ids) and plan["adiadas"] == []
    cap = math.floor(thr.agenda.fracao_max_revisao * thr.agenda.questoes_por_dia)
    assert max(len(d["revisoes"]) for d in plan["dias"]) <= cap


def test_backlog_beyond_the_ceiling_is_reported_not_hidden(conn, thr):
    add_reviews(conn, 100, TODAY - timedelta(days=1))
    plan = build_plan(conn, thr, TODAY)
    planned = sum(len(d["revisoes"]) for d in plan["dias"])
    assert planned == 12 * 7 and len(plan["adiadas"]) == 100 - planned
    assert all(len(d["revisoes"]) == 12 and d["questoes"] <= 20 for d in plan["dias"])  # teto respeitado


def test_reviews_do_not_crowd_out_new_practice(conn, thr):
    add_reviews(conn, 40, TODAY - timedelta(days=1))
    plan = build_plan(conn, thr, TODAY)
    for d in plan["dias"]:
        practice = sum(e["quantidade"] for e in d["entradas"] if e["tipo"] != "explicacao")
        assert practice >= thr.agenda.questoes_por_dia - 12


def test_review_is_not_planned_before_its_due_date(conn, thr):
    ids = add_reviews(conn, 3, TODAY + timedelta(days=4))
    plan = build_plan(conn, thr, TODAY)
    by_day = {d["data"]: d["revisoes"] for d in plan["dias"]}
    assert all(not by_day[(TODAY + timedelta(days=k)).isoformat()] for k in range(4))
    assert sorted(by_day[(TODAY + timedelta(days=4)).isoformat()]) == sorted(ids)


def test_weak_skills_get_more_time_than_strong_ones(conn, thr):
    set_mastery(conn, {"H1": 0.10, "H2": 0.30, "H3": 0.60, "H4": 0.75, "H5": 0.95})
    minutes = build_plan(conn, thr, TODAY)["minutos_por_habilidade"]
    assert minutes["MT-H1"] > minutes["MT-H3"] > minutes["MT-H5"]
    assert minutes["MT-H1"] >= minutes["MT-H2"] > minutes["MT-H4"]


def test_low_mastery_skill_gets_one_explanation_first(conn, thr):
    set_mastery(conn, {"H1": 0.10, "H2": 0.55, "H3": 0.55, "H4": 0.55, "H5": 0.55})
    plan = build_plan(conn, thr, TODAY)
    explanations = [(d["data"], e["skill"]) for d in plan["dias"] for e in d["entradas"]
                    if e["tipo"] == "explicacao"]
    assert explanations == [(TODAY.isoformat(), "MT-H1")]
    first = plan["dias"][0]["entradas"]
    kinds = [e["tipo"] for e in first if e["skill"] == "MT-H1"]
    assert kinds[0] == "explicacao" and "reforco" in kinds


def test_plan_never_exceeds_the_questions_that_exist(conn, thr):
    conn.execute("DELETE FROM items WHERE id NOT IN (SELECT id FROM items i WHERE"
                 " (SELECT COUNT(*) FROM items j WHERE j.skill_id = i.skill_id AND j.id <= i.id) <= 4)")
    conn.commit()
    plan = build_plan(conn, thr, TODAY)
    per_skill = {}
    for d in plan["dias"]:
        for e in d["entradas"]:
            if e["tipo"] != "explicacao":
                per_skill[e["skill"]] = per_skill.get(e["skill"], 0) + e["quantidade"]
    assert max(per_skill.values()) <= 4                      # só há 4 questões por habilidade
    assert len(per_skill) == len(SKILLS)                     # e todas aparecem na semana


def test_plan_is_deterministic_and_read_only(conn, thr):
    add_reviews(conn, 10, TODAY)
    before = conn.execute("SELECT COUNT(*) FROM study_plan").fetchone()[0]
    assert build_plan(conn, thr, TODAY) == build_plan(conn, thr, TODAY)
    assert conn.execute("SELECT COUNT(*) FROM study_plan").fetchone()[0] == before


# ---------------------------------------------------------------- replanejar
def test_replan_persists_and_is_idempotent(conn, thr):
    replan(conn, thr, TODAY)
    first = [tuple(r) for r in conn.execute("SELECT data, skill_id, tipo, duracao_min, quantidade FROM study_plan ORDER BY id")]
    assert first and {r[0] for r in first} == {(TODAY + timedelta(days=k)).isoformat() for k in range(7)}
    replan(conn, thr, TODAY)
    again = [tuple(r) for r in conn.execute("SELECT data, skill_id, tipo, duracao_min, quantidade FROM study_plan ORDER BY id")]
    assert again == first


def test_end_of_day_replan_closes_today_and_rebuilds_tomorrow_on(conn, thr):
    replan(conn, thr, TODAY)
    s = StudySession(conn, thr, today=TODAY)
    answered = 0
    while answered < 8:
        step = s.next_step()
        if step["tipo"] == "explicacao":
            continue
        gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
        s.answer(step["item_id"], "A" if gab != "A" else "B")      # erra: alimenta o caderno
        answered += 1
    tomorrow = TODAY + timedelta(days=1)
    plan = replan(conn, thr, tomorrow)
    assert plan["inicio"] == tomorrow.isoformat()
    # hoje ficou registrado, com o que foi feito
    today_rows = conn.execute("SELECT * FROM study_plan WHERE data=?", (TODAY.isoformat(),)).fetchall()
    assert today_rows and any(r["feito"] for r in today_rows)
    assert not all(r["feito"] for r in today_rows)             # só 8 de 20 questões: o resto não foi feito
    # as 8 questões erradas voltam amanhã
    assert len(plan["dias"][0]["revisoes"]) == 6               # limitado pela meta de 30%
    assert plan["adiadas"] == [] or len(plan["adiadas"]) < 8
    assert load_plan(conn, tomorrow)[0]["tipo"] == "revisao"


def test_close_days_ignores_future_days(conn, thr):
    replan(conn, thr, TODAY)
    assert close_days(conn, TODAY) == 0
    assert conn.execute("SELECT COUNT(*) FROM study_plan WHERE feito=1").fetchone()[0] == 0


def test_replan_after_study_gives_less_time_to_the_skill_that_improved(conn, thr):
    before = build_plan(conn, thr, TODAY)["minutos_por_habilidade"]
    set_mastery(conn, {"H1": 0.97})
    after = build_plan(conn, thr, TODAY)["minutos_por_habilidade"]
    assert after.get("MT-H1", 0) < before["MT-H1"]


# ---------------------------------------------------------------- sessão x cota
def test_session_respects_the_daily_review_cap(conn, thr):
    add_reviews(conn, 40, TODAY - timedelta(days=1))
    s = StudySession(conn, thr, today=TODAY)
    kinds = []
    while len(kinds) < 20:
        step = s.next_step()
        if step["tipo"] == "explicacao":
            continue
        kinds.append(step["tipo"])
        gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
        s.answer(step["item_id"], gab)
    quota = review_quota(40, 20, 0.30, 0.60, 7)
    assert kinds.count("revisao") == quota == 6
    assert kinds.count("pratica") == 20 - quota
    assert s.progress_today()["revisoes"] == quota


def test_session_serves_reviews_beyond_the_cap_when_nothing_new_is_left(conn, thr):
    conn.execute("DELETE FROM items WHERE id > 2")        # só 2 questões no banco
    conn.commit()
    add_reviews(conn, 2, TODAY - timedelta(days=1))
    thr2 = replace(thr, agenda=replace(thr.agenda, fracao_revisao=0.0, fracao_max_revisao=0.0))
    s = StudySession(conn, thr2, today=TODAY)
    assert s.next_step()["tipo"] == "revisao"             # cota zero, mas não há mais nada a oferecer


def test_practice_comes_in_blocks_not_one_question_per_skill(conn, thr):
    """Sem blocos, um aluno novo veria 1 questão de cada uma de ~20 habilidades por dia."""
    day = build_plan(conn, thr, TODAY)["dias"][0]
    practice = [e for e in day["entradas"] if e["tipo"] != "explicacao"]
    assert len(practice) <= math.ceil(day["questoes"] / thr.agenda.bloco_por_habilidade)
    assert sum(1 for e in practice if e["quantidade"] >= thr.agenda.bloco_por_habilidade) >= len(practice) - 1
