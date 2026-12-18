"""Testes da camada de sessão: motor + banco + caderno de erros, tudo offline."""
import socket
from datetime import date, timedelta
from pathlib import Path

import pytest

from tutor import db
from tutor.config import load_thresholds
from tutor.session import StudySession

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
TODAY = date(2026, 12, 17)
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17",
          "file_hash": "d" * 64}


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    skills = {}
    for code in ("H1", "H2", "H3"):
        skills[code] = db.add_skill(
            c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": f"Habilidade {code}"}, sid)
    c.execute("INSERT INTO skill_prereqs (skill_id, prereq_id, revisado_por) VALUES (?,?,?)",
              (skills["H2"], skills["H1"], "teste"))
    n = 100
    for code, skill_id in skills.items():
        for k in range(6):
            n += 1
            db.add_item(
                c, {"area": "MT", "ano": 2023, "numero_questao": n, "enunciado": f"q{n}",
                    "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABCDE"[k % 5],
                    "imagem_path": f"images/{n}.png", "nu_param_b": -1.0 + 0.4 * k},
                skill_id=skill_id, source_id=sid)
    c.commit()
    return c


@pytest.fixture()
def thr():
    return load_thresholds(CONFIG)


def make(conn, thr, today=TODAY):
    return StudySession(conn, thr, today=today)


def gabarito(conn, item_id):
    return conn.execute("SELECT gabarito FROM items WHERE id=?", (item_id,)).fetchone()[0]


def wrong_letter(conn, item_id):
    return "A" if gabarito(conn, item_id) != "A" else "B"


def test_first_step_is_explanation_with_cited_source_then_practice(conn, thr):
    s = make(conn, thr)
    step = s.next_step()
    assert step["tipo"] == "explicacao" and step["skill"] == "MT-H1"
    assert step["habilidade"]["descricao"] == "Habilidade H1"
    assert step["fonte"]["document"] == "Matriz (teste)" and step["fonte"]["locator"] == "p. 13"
    assert s.next_step()["tipo"] == "pratica"  # a explicação é oferecida uma vez


def test_locked_skill_is_not_offered_until_prerequisite_is_mastered(conn, thr):
    s = make(conn, thr)
    skills_seen = set()
    for _ in range(5):
        step = s.next_step()
        skills_seen.add(step["skill"])
        if step["tipo"] == "pratica":
            s.answer(step["item_id"], gabarito(conn, step["item_id"]))
    assert "MT-H2" not in skills_seen   # H2 depende de H1, que ainda não foi dominada
    assert "MT-H3" in skills_seen or "MT-H1" in skills_seen


def test_answer_persists_attempt_student_state_and_item_rating(conn, thr):
    s = make(conn, thr)
    s.next_step()
    step = s.next_step()
    item = step["item_id"]
    before = conn.execute("SELECT elo_dificuldade FROM items WHERE id=?", (item,)).fetchone()[0]
    fb = s.answer(item, gabarito(conn, item), time_s=12.5)
    assert fb["correta"] is True
    att = conn.execute("SELECT * FROM attempts WHERE item_id=?", (item,)).fetchone()
    assert att["acertou"] == 1 and att["marcada"] == gabarito(conn, item) and att["tempo_s"] == 12.5
    st = conn.execute("SELECT * FROM student_skill").fetchone()
    assert st["p_domina"] > thr.bkt.p_init and st["ultima_pratica"] == TODAY.isoformat()
    after = conn.execute("SELECT elo_dificuldade FROM items WHERE id=?", (item,)).fetchone()[0]
    assert after is not None and (before is None or after != before)
    assert conn.execute("SELECT COUNT(*) FROM review_queue").fetchone()[0] == 0  # acerto não vai ao caderno


def test_wrong_answer_enters_error_notebook_due_tomorrow(conn, thr):
    s = make(conn, thr)
    s.next_step()
    item = s.next_step()["item_id"]
    fb = s.answer(item, wrong_letter(conn, item))
    assert fb["correta"] is False
    row = conn.execute("SELECT * FROM review_queue WHERE item_id=?", (item,)).fetchone()
    assert row["proxima_revisao"] == (TODAY + timedelta(days=1)).isoformat()
    assert row["intervalo"] == 1 and row["repeticoes"] == 0


def test_due_review_comes_first_and_intervals_grow(conn, thr):
    s = make(conn, thr)
    s.next_step()
    item = s.next_step()["item_id"]
    s.answer(item, wrong_letter(conn, item))

    same_day = make(conn, thr)
    assert same_day.next_step()["tipo"] != "revisao"          # ainda não venceu

    day2 = make(conn, thr, today=TODAY + timedelta(days=1))
    step = day2.next_step()
    assert step["tipo"] == "revisao" and step["item_id"] == item
    day2.answer(item, gabarito(conn, item))
    r1 = conn.execute("SELECT intervalo, repeticoes FROM review_queue WHERE item_id=?", (item,)).fetchone()

    day3 = make(conn, thr, today=TODAY + timedelta(days=2))
    assert day3.next_step()["item_id"] == item
    day3.answer(item, gabarito(conn, item))
    r2 = conn.execute("SELECT intervalo, repeticoes FROM review_queue WHERE item_id=?", (item,)).fetchone()
    assert r2["intervalo"] > r1["intervalo"] and r2["repeticoes"] == r1["repeticoes"] + 1


def test_state_survives_a_new_session_object(conn, thr):
    s = make(conn, thr)
    answered = 0
    while answered < 3:
        step = s.next_step()
        if step["tipo"] == "explicacao":
            continue
        s.answer(step["item_id"], gabarito(conn, step["item_id"]))
        answered += 1
    saved = {k: (s.tutor.p(k), s.tutor.student_rating(k)) for k in s.tutor.skills}
    again = make(conn, thr)
    for k, (p, r) in saved.items():
        assert again.tutor.p(k) == pytest.approx(p)
        assert again.tutor.student_rating(k) == pytest.approx(r)
    done = {a["item_id"] for a in conn.execute("SELECT item_id FROM attempts")}
    step = again.next_step()
    while step["tipo"] == "explicacao":
        step = again.next_step()
    assert step["item_id"] not in done


def test_feedback_level_1_content(conn, thr):
    s = make(conn, thr)
    s.next_step()
    item = s.next_step()["item_id"]
    fb = s.answer(item, wrong_letter(conn, item))
    assert fb["gabarito"] == gabarito(conn, item) and fb["marcada"] == wrong_letter(conn, item)
    assert fb["habilidade"]["codigo"] == "H1" and fb["habilidade"]["fonte"]["document"] == "Matriz (teste)"
    assert fb["imagem"].startswith("images/")
    assert fb["distribuicao"] is None                      # ainda sem dados dos microdados
    conn.execute("INSERT INTO item_alt_stats VALUES (?,?,?,1)", (item, "A", 10))
    conn.execute("INSERT INTO item_alt_stats VALUES (?,?,?,1)", (item, "B", 30))
    fb2 = make(conn, thr).answer(item, "A")
    assert fb2["distribuicao"] == {"A": 10, "B": 30} and fb2["distribuicao_pct"] == {"A": 25.0, "B": 75.0}
    assert fb["taxa_acerto_nacional"] is None and fb["distribuicao_pct"] is None


def test_invalid_answers_are_rejected(conn, thr):
    s = make(conn, thr)
    item = s.next_step() and s.next_step()["item_id"]
    with pytest.raises(ValueError):
        s.answer(item, "Z")
    with pytest.raises(ValueError):
        s.answer(99999, "A")


def test_session_ends_when_nothing_is_left(conn, thr):
    s = make(conn, thr)
    for _ in range(500):
        step = s.next_step()
        if step is None:
            break
        if step["tipo"] != "explicacao":
            s.answer(step["item_id"], gabarito(conn, step["item_id"]))
    assert s.next_step() is None


def test_full_session_runs_with_the_network_disabled(conn, thr, monkeypatch):
    """Requisito: o produto funciona offline. Qualquer tentativa de rede quebra o teste."""
    def no_network(*a, **k):
        raise AssertionError("tentativa de acesso à rede durante a sessão")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    s = make(conn, thr)
    answered = 0
    for i in range(60):
        step = s.next_step()
        if step is None:
            break
        if step["tipo"] == "explicacao":
            continue
        item = step["item_id"]
        s.answer(item, gabarito(conn, item) if i % 3 else wrong_letter(conn, item))
        answered += 1
    assert answered >= 10


def test_session_is_deterministic(conn, thr):
    def run(c):
        s = make(c, thr)
        out = []
        for i in range(25):
            step = s.next_step()
            if step is None:
                break
            out.append((step["tipo"], step.get("item_id")))
            if step["tipo"] != "explicacao":
                s.answer(step["item_id"], gabarito(c, step["item_id"]) if i % 2 else wrong_letter(c, step["item_id"]))
        return out

    first = run(conn)
    conn.execute("DELETE FROM attempts"); conn.execute("DELETE FROM student_skill"); conn.execute("DELETE FROM student_global")
    conn.execute("DELETE FROM review_queue"); conn.execute("UPDATE items SET elo_dificuldade=NULL")
    conn.commit()
    assert run(conn) == first


def test_practice_is_spread_across_skills_even_when_the_student_keeps_failing(conn, thr):
    """Sem isto, quem erra fica preso na habilidade de menor domínio e as outras nunca aparecem."""
    s = make(conn, thr)
    practiced = []
    for _ in range(40):
        step = s.next_step()
        if step is None or len(practiced) >= 10:
            break
        if step["tipo"] != "pratica":
            if step["tipo"] == "explicacao":
                continue
            s.answer(step["item_id"], gabarito(conn, step["item_id"]))  # revisão correta: não conta
            continue
        practiced.append(step["skill"])
        s.answer(step["item_id"], wrong_letter(conn, step["item_id"]))
    assert len(set(practiced)) >= 2, practiced
    longest = max(sum(1 for _ in g) for _, g in __import__("itertools").groupby(practiced))
    assert longest <= 6, practiced
