"""Banco para hospedagem pública: sem texto de questões (D27)."""
import sqlite3

import pytest

from tutor import db, search
from tutor.demo import build_public_db

STEM = "Uma loja vende camisetas por R$ 40,00 cada e oferece vinte e cinco por cento de desconto na compra de três unidades."
SRC = {"document": "Enem 2023, prova (teste)", "locator": "https://x.test/p.pdf", "year": 2023, "license": "A CONFIRMAR",
       "accessed_at": "2026-12-17", "file_hash": "b" * 64}


@pytest.fixture()
def source_db(tmp_path):
    path = tmp_path / "tutor.db"
    c = db.connect(str(path)); db.init_db(c)
    sid = db.add_source(c, SRC)
    skill = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": "H1", "descricao": "Resolver problemas com porcentagem"}, sid)
    for k in range(3):
        db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 136 + k, "enunciado": f"{STEM} Variante número {k}.",
                        "alternativas": {x: f"alternativa {x} da questão {k}" for x in "ABCDE"}, "gabarito": "ABC"[k],
                        "imagem_path": f"images/{k}.png", "nu_param_b": 1.0 + k}, skill_id=skill, source_id=sid)
    c.execute("INSERT INTO item_alt_stats VALUES (1,'A',10,?)", (sid,))
    db.add_explanation(c, texto="Explicação gerada a partir do enunciado.", origem="gerada", source_id=sid, item_id=1,
                       generated={"model": "m", "generated_at": "2026-12-17", "snippets_used": ["x"], "reviewed": False})
    c.execute("INSERT INTO attempts (item_id, skill_id, marcada, acertou, criado_em) VALUES (1,1,'A',1,'2026-12-17T10:00:00')")
    c.commit()
    search.search(c, "porcentagem")                 # cria o índice, que guarda o texto das questões
    c.close()
    return path


def test_public_db_has_no_question_text_images_index_or_student_data(source_db, tmp_path):
    out = tmp_path / "demo.db"
    info = build_public_db(str(source_db), str(out))
    assert info["questoes"] == 3
    c = sqlite3.connect(str(out)); c.row_factory = sqlite3.Row
    assert c.execute("SELECT COUNT(*) FROM items WHERE enunciado <> '' OR alternativas <> '{}' OR imagem_path IS NOT NULL").fetchone()[0] == 0
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "search_fts" not in tables and "search_meta" not in tables
    for t in ("explanations", "alt_explanations", "attempts", "student_skill", "review_queue", "essays"):
        assert c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == 0, t
    raw = out.read_bytes()
    assert STEM[:40].encode() not in raw and b"alternativa A da" not in raw and b"Explica" not in raw


def test_public_db_keeps_what_the_demo_needs(source_db, tmp_path):
    out = tmp_path / "demo.db"; build_public_db(str(source_db), str(out))
    c = sqlite3.connect(str(out)); c.row_factory = sqlite3.Row
    row = c.execute("SELECT ano, numero_questao, gabarito, skill_id, nu_param_b FROM items WHERE numero_questao=137").fetchone()
    assert tuple(row) == (2023, 137, "B", 1, 2.0)
    assert c.execute("SELECT COUNT(*) FROM skills").fetchone()[0] == 1 and c.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 1
    assert c.execute("SELECT n FROM item_alt_stats").fetchone()[0] == 10


def test_public_db_refuses_to_overwrite_and_the_original_is_untouched(source_db, tmp_path):
    out = tmp_path / "demo.db"; build_public_db(str(source_db), str(out))
    with pytest.raises(FileExistsError):
        build_public_db(str(source_db), str(out))
    c = sqlite3.connect(str(source_db))
    assert c.execute("SELECT COUNT(*) FROM items WHERE enunciado <> ''").fetchone()[0] == 3
