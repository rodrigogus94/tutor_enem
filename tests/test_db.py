"""Testes do esquema e das travas de fonte no banco."""
import sqlite3

import pytest

from tutor import db
from tutor.ingest.validator import SourceValidationError

HASH = "b" * 64

SOURCE = {
    "document": "Prova Enem (exemplo)",
    "locator": "p. 3",
    "year": 2023,
    "license": "CC BY-ND 3.0 (a confirmar)",
    "accessed_at": "2026-12-17",
    "file_hash": HASH,
}

ITEM = {
    "area": "MT",
    "numero_questao": 136,
    "ano": 2023,
    "enunciado": "Quanto é 2 + 2?",
    "alternativas": {"A": "1", "B": "2", "C": "3", "D": "4", "E": "5"},
    "gabarito": "D",
}


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    return c


@pytest.fixture()
def ids(conn):
    source_id = db.add_source(conn, SOURCE)
    skill_id = db.add_skill(
        conn,
        {
            "area": "MT",
            "competencia": 1,
            "codigo": "H1",
            "descricao": "Reconhecer números naturais.",
        },
        source_id,
    )
    return source_id, skill_id


def test_all_tables_exist(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    expected = {
        "sources", "skills", "skill_prereqs", "items", "explanations", "alt_explanations",
        "videos", "student_skill", "attempts", "review_queue", "study_plan", "mock_exams",
        "mock_exam_items", "essays", "providers", "item_alt_stats",
    }
    assert expected <= names


def test_foreign_keys_are_on(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_providers_table_never_stores_keys(conn):
    cols = [r[1].lower() for r in conn.execute("PRAGMA table_info(providers)")]
    assert not any(w in c for c in cols for w in ("key", "chave", "token", "secret", "senha"))


def test_add_source_validates(conn):
    with pytest.raises(SourceValidationError):
        db.add_source(conn, {**SOURCE, "file_hash": "curto"})
    assert conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 0


def test_item_requires_existing_source_and_skill(conn, ids):
    source_id, skill_id = ids
    item_id = db.add_item(conn, ITEM, skill_id=skill_id, source_id=source_id)
    assert item_id > 0
    with pytest.raises(sqlite3.IntegrityError):
        db.add_item(conn, ITEM, skill_id=skill_id, source_id=999)
    with pytest.raises(sqlite3.IntegrityError):
        db.add_item(conn, ITEM, skill_id=999, source_id=source_id)


def test_item_rejects_invalid_answer_key(conn, ids):
    source_id, skill_id = ids
    with pytest.raises(sqlite3.IntegrityError):
        db.add_item(conn, {**ITEM, "gabarito": "Z"}, skill_id=skill_id, source_id=source_id)


def test_skill_requires_source(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.add_skill(
            conn,
            {"area": "MT", "competencia": 1, "codigo": "H1", "descricao": "x"},
            source_id=999,
        )


def test_generated_explanation_requires_metadata(conn, ids):
    source_id, skill_id = ids
    item_id = db.add_item(conn, ITEM, skill_id=skill_id, source_id=source_id)
    with pytest.raises(SourceValidationError):
        db.add_explanation(
            conn, item_id=item_id, texto="porque sim", origem="gerada", source_id=source_id
        )


def test_generated_explanation_starts_unreviewed(conn, ids):
    source_id, skill_id = ids
    item_id = db.add_item(conn, ITEM, skill_id=skill_id, source_id=source_id)
    exp_id = db.add_explanation(
        conn,
        item_id=item_id,
        texto="2 + 2 = 4",
        origem="gerada",
        source_id=source_id,
        generated={
            "model": "modelo-exemplo",
            "generated_at": "2026-12-17",
            "snippets_used": ["trecho"],
            "reviewed": False,
        },
    )
    row = conn.execute("SELECT origem, revisada, modelo FROM explanations WHERE id=?", (exp_id,)).fetchone()
    assert (row["origem"], row["revisada"], row["modelo"]) == ("gerada", 0, "modelo-exemplo")


def test_explanation_without_source_is_blocked(conn, ids):
    _, skill_id = ids
    source_id, _ = ids
    item_id = db.add_item(conn, ITEM, skill_id=skill_id, source_id=source_id)
    with pytest.raises(sqlite3.IntegrityError):
        db.add_explanation(conn, item_id=item_id, texto="x", origem="citada", source_id=None)


def test_invalid_origin_is_blocked(conn, ids):
    source_id, skill_id = ids
    item_id = db.add_item(conn, ITEM, skill_id=skill_id, source_id=source_id)
    with pytest.raises(sqlite3.IntegrityError):
        db.add_explanation(conn, item_id=item_id, texto="x", origem="inventada", source_id=source_id)


def test_video_requires_source_and_valid_range(conn, ids):
    source_id, skill_id = ids
    vid = db.add_video(
        conn, titulo="Aula", url="https://exemplo.invalid/v", inicio_s=10, fim_s=70,
        skill_id=skill_id, source_id=source_id,
    )
    assert vid > 0
    with pytest.raises(sqlite3.IntegrityError):
        db.add_video(
            conn, titulo="Aula", url="https://exemplo.invalid/v", inicio_s=70, fim_s=10,
            skill_id=skill_id, source_id=source_id,
        )


def test_init_db_is_idempotent(conn):
    db.init_db(conn)
    db.init_db(conn)
