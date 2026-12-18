"""Testes do provão: montagem, cronômetro, relatório e prontidão."""
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from tutor import db
from tutor.config import load_thresholds
from tutor.exam import (ExamError, build_mock, distribution_distance, finish_exam, history,
                        load_report, official_items, readiness, start_exam, submit, time_limit_min,
                        view_exam)

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
NOW = datetime(2026, 12, 18, 14, 0, 0)
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17",
          "file_hash": "b" * 64}
SKILLS = ("H1", "H2", "H3", "H4", "H5")


@pytest.fixture()
def thr():
    return load_thresholds(CONFIG)


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    ids = {code: db.add_skill(
        c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": f"Habilidade {code}"}, sid)
        for code in SKILLS}
    n = 0
    for year in (2021, 2022, 2023, 2024):
        number = 135
        for k in range(9):
            for code in SKILLS[:5 if k < 6 else 3]:      # H1..H3 aparecem mais que H4 e H5
                number += 1
                n += 1
                db.add_item(
                    c, {"area": "MT", "ano": year, "numero_questao": number, "enunciado": f"q{n}",
                        "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABCDE"[n % 5],
                        "imagem_path": f"images/{n}.png", "nu_param_b": -1.0 + 0.1 * (n % 30)},
                    skill_id=ids[code], source_id=sid)
    c.commit()
    return c


def gab(conn, item):
    return conn.execute("SELECT gabarito FROM items WHERE id=?", (item,)).fetchone()[0]


def wrong(conn, item):
    return "A" if gab(conn, item) != "A" else "B"


# ------------------------------------------------------------ montagem
def test_official_exam_is_the_years_questions_in_original_order(conn):
    ids = official_items(conn, 2022)
    rows = conn.execute(f"SELECT ano, numero_questao FROM items WHERE id IN ({','.join('?'*len(ids))})", ids).fetchall()
    assert {r["ano"] for r in rows} == {2022}
    nums = [conn.execute("SELECT numero_questao FROM items WHERE id=?", (i,)).fetchone()[0] for i in ids]
    assert nums == sorted(nums)
    with pytest.raises(ExamError):
        official_items(conn, 1999)


def test_mock_exam_skips_seen_questions_and_matches_the_reference_distribution(conn):
    seen = {r[0] for r in conn.execute("SELECT id FROM items WHERE ano=2021")}
    built = build_mock(conn, 30, seen, seed=1)
    assert len(built["item_ids"]) == 30 == len(set(built["item_ids"]))
    assert not set(built["item_ids"]) & seen and built["repetidas"] == 0
    assert built["distancia_distribuicao"] < 0.08, built      # critério do prompt, medido


def test_mock_exam_mixes_difficulties(conn):
    pool = [r[0] for r in conn.execute("SELECT nu_param_b FROM items")]
    built = build_mock(conn, 30, set(), seed=3)
    marks = ",".join("?" * 30)
    b = [r[0] for r in conn.execute(f"SELECT nu_param_b FROM items WHERE id IN ({marks})", built["item_ids"])]
    assert statistics.pstdev(b) >= 0.7 * statistics.pstdev(pool)


def test_mock_exam_is_deterministic_per_seed_and_varies_between_seeds(conn):
    a, b = build_mock(conn, 20, set(), seed=7), build_mock(conn, 20, set(), seed=7)
    assert a == b
    assert build_mock(conn, 20, set(), seed=8)["item_ids"] != a["item_ids"]


def test_mock_exam_reports_repeats_when_there_are_not_enough_new_questions(conn):
    seen = {r[0] for r in conn.execute("SELECT id FROM items WHERE ano <> 2024")}
    total_new = conn.execute("SELECT COUNT(*) FROM items WHERE ano=2024").fetchone()[0]
    built = build_mock(conn, total_new + 5, seen, seed=1)
    assert built["repetidas"] == 5 and len(built["item_ids"]) == total_new + 5
    with pytest.raises(ExamError):
        build_mock(conn, 10_000, set())


def test_distribution_distance_is_zero_for_the_whole_bank_and_large_for_one_skill(conn):
    all_ids = [r[0] for r in conn.execute("SELECT id FROM items")]
    assert distribution_distance(conn, all_ids) == pytest.approx(0.0)
    one = [r[0] for r in conn.execute("SELECT i.id FROM items i JOIN skills s ON s.id=i.skill_id WHERE s.codigo='H1'")]
    assert distribution_distance(conn, one) > 0.5


def test_time_limit_follows_the_edital_proportion(thr):
    assert time_limit_min(thr, 45) == 150      # 300 min / 90 questões x 45 (Edital 2023, item 3.5)
    assert time_limit_min(thr, 12) == 40


# ---------------------------------------------------------- ciclo de vida
def test_only_one_exam_can_be_open(conn, thr):
    start_exam(conn, thr, "diagnostico", NOW)
    with pytest.raises(ExamError, match="em andamento"):
        start_exam(conn, thr, "montado", NOW)


def test_view_never_leaks_the_answer_key_and_counts_down(conn, thr):
    ex = start_exam(conn, thr, "oficial", NOW, year=2023)
    v = view_exam(conn, ex["id"], NOW + timedelta(minutes=10))
    assert "gabarito" not in str(v).lower()
    assert v["segundos_restantes"] == (ex["limite_min"] - 10) * 60 and len(v["itens"]) == ex["questoes"]


def test_submit_rules_deadline_membership_and_clearing(conn, thr):
    ex = start_exam(conn, thr, "diagnostico", NOW)
    item = view_exam(conn, ex["id"], NOW)["itens"][0]["item_id"]
    submit(conn, ex["id"], item, "C", NOW + timedelta(minutes=1))
    submit(conn, ex["id"], item, None, NOW + timedelta(minutes=2))      # apagar a marcação
    assert view_exam(conn, ex["id"], NOW)["itens"][0]["marcada"] is None
    with pytest.raises(ExamError, match="não pertence"):
        submit(conn, ex["id"], 999999, "A", NOW)
    with pytest.raises(ExamError, match="inválida"):
        submit(conn, ex["id"], item, "Z", NOW)
    with pytest.raises(ExamError, match="tempo esgotado"):
        submit(conn, ex["id"], item, "A", NOW + timedelta(minutes=ex["limite_min"] + 1))


def test_finish_builds_the_report_and_feeds_the_engine(conn, thr):
    ex = start_exam(conn, thr, "diagnostico", NOW, seed=5)
    items = [i["item_id"] for i in view_exam(conn, ex["id"], NOW)["itens"]]
    for k, item in enumerate(items):
        if k < 6:
            submit(conn, ex["id"], item, gab(conn, item), NOW + timedelta(minutes=k))
        elif k < 10:
            submit(conn, ex["id"], item, wrong(conn, item), NOW + timedelta(minutes=k))
        # as 2 últimas ficam em branco
    rep = finish_exam(conn, thr, ex["id"], NOW + timedelta(minutes=30))

    assert rep["questoes"] == 12 and rep["acertos"] == 6 and rep["em_branco"] == 2
    assert rep["nota_pct"] == 50.0 and rep["duracao_min"] == 30.0
    assert sum(s["questoes"] for s in rep["por_habilidade"]) == 12
    assert rep["mais_fracas"] and rep["mais_fracas"][0]["taxa"] <= rep["mais_fracas"][-1]["taxa"]
    assert rep["taxa_nacional"] is None and "fetch_results" in rep["taxa_nacional_nota"]
    assert "não" in rep["nota_tri"]
    # o motor aprendeu com as 10 respostas, não com as 2 em branco
    ctx = conn.execute("SELECT contexto, COUNT(*) n FROM attempts GROUP BY contexto").fetchall()
    assert {r["contexto"]: r["n"] for r in ctx} == {"provao": 10}
    assert conn.execute("SELECT COUNT(*) FROM review_queue").fetchone()[0] == 4      # os 4 erros
    assert any(s["dominio_depois"] != s["dominio_antes"] for s in rep["por_habilidade"])
    # agenda refeita a partir de amanhã
    first_day = conn.execute("SELECT MIN(data) FROM study_plan").fetchone()[0]
    assert first_day == (NOW.date() + timedelta(days=1)).isoformat() and rep["agenda_replanejada"]
    # histórico e relatório gravado
    assert load_report(conn, ex["id"])["acertos"] == 6
    assert history(conn)[0]["nota_pct"] == 50.0
    with pytest.raises(ExamError, match="encerrado"):
        finish_exam(conn, thr, ex["id"], NOW)
    with pytest.raises(ExamError, match="encerrado"):
        submit(conn, ex["id"], items[0], "A", NOW)


def test_a_new_mock_exam_after_finishing_has_only_unseen_questions(conn, thr):
    ex = start_exam(conn, thr, "montado", NOW, n=20, seed=1)
    first = {i["item_id"] for i in view_exam(conn, ex["id"], NOW)["itens"]}
    finish_exam(conn, thr, ex["id"], NOW + timedelta(minutes=5))
    ex2 = start_exam(conn, thr, "montado", NOW, n=20, seed=1)
    second = {i["item_id"] for i in view_exam(conn, ex2["id"], NOW)["itens"]}
    assert not first & second


def test_official_exam_report_uses_national_rate_when_available(conn, thr):
    conn.execute("UPDATE items SET taxa_acerto_inep = 0.3")
    conn.commit()
    ex = start_exam(conn, thr, "oficial", NOW, year=2024)
    rep = finish_exam(conn, thr, ex["id"], NOW + timedelta(minutes=1))
    assert rep["taxa_nacional"] == 0.3 and rep["taxa_nacional_nota"] is None


# ------------------------------------------------------------- prontidão
def seed_attempts(conn, outcomes):
    items = [r[0] for r in conn.execute("SELECT id FROM items ORDER BY id")]
    for k, ok in enumerate(outcomes):
        item = items[k % len(items)]
        sk = conn.execute("SELECT skill_id FROM items WHERE id=?", (item,)).fetchone()[0]
        conn.execute("INSERT INTO attempts (item_id, skill_id, marcada, acertou, criado_em) VALUES (?,?,?,?,?)",
                     (item, sk, "A", int(ok), "2026-12-17T10:00:00"))
    conn.commit()


def test_readiness_needs_coverage_and_enough_stable_answers(conn, thr):
    r = readiness(conn, thr)
    assert not r["pronto"] and r["cobertura"] == 0.0 and r["estavel"] is None
    seed_attempts(conn, [k % 2 == 0 for k in range(80)])        # 80 respostas, ~50% o tempo todo
    r = readiness(conn, thr)
    assert r["cobertura"] == 1.0 and r["estavel"] is True and r["pronto"] and r["motivos"] == []


def test_readiness_says_not_ready_while_performance_is_still_changing(conn, thr):
    seed_attempts(conn, [False] * 20 + [True] * 20 + [False] * 5 + [True] * 35)
    r = readiness(conn, thr)
    assert r["estavel"] is False and not r["pronto"] and "mudando" in " ".join(r["motivos"])
