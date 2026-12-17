"""Testes do carregamento de pré-requisitos (definidos e revisados à mão)."""
import pytest

from tutor import db
from tutor.knowledge.prereqs import PrereqError, load_prereqs

SOURCE = {
    "document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
    "license": "teste", "accessed_at": "2026-12-17", "file_hash": "c" * 64,
}


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    for code in ("H1", "H2", "H3"):
        db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": code}, sid)
    return c


def edges(conn):
    q = """SELECT s.codigo a, p.codigo b FROM skill_prereqs sp
           JOIN skills s ON s.id = sp.skill_id JOIN skills p ON p.id = sp.prereq_id"""
    return {(r["a"], r["b"]) for r in conn.execute(q)}


def test_load_edges_and_reviewer(conn):
    n = load_prereqs(conn, {"H2": ["H1"], "H3": ["H1", "H2"], "H1": []}, "MT", reviewer="Rodrigo")
    assert n == 3
    assert edges(conn) == {("H2", "H1"), ("H3", "H1"), ("H3", "H2")}
    assert conn.execute("SELECT DISTINCT revisado_por FROM skill_prereqs").fetchone()[0] == "Rodrigo"


def test_reviewer_is_mandatory(conn):
    with pytest.raises(PrereqError):
        load_prereqs(conn, {"H2": ["H1"]}, "MT", reviewer="")


def test_unknown_code_is_rejected(conn):
    with pytest.raises(PrereqError):
        load_prereqs(conn, {"H2": ["H99"]}, "MT", reviewer="Rodrigo")
    assert edges(conn) == set()


def test_cycle_is_rejected_and_nothing_is_saved(conn):
    with pytest.raises(PrereqError):
        load_prereqs(conn, {"H1": ["H2"], "H2": ["H1"]}, "MT", reviewer="Rodrigo")
    assert edges(conn) == set()


def test_self_prereq_is_rejected(conn):
    with pytest.raises(PrereqError):
        load_prereqs(conn, {"H1": ["H1"]}, "MT", reviewer="Rodrigo")


def test_reload_replaces_previous_edges(conn):
    load_prereqs(conn, {"H2": ["H1"]}, "MT", reviewer="Rodrigo")
    load_prereqs(conn, {"H3": ["H2"]}, "MT", reviewer="Rodrigo")
    assert edges(conn) == {("H3", "H2")}
