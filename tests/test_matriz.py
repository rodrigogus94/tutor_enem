"""Testes da extração das habilidades de Matemática da Matriz de Referência."""
from pathlib import Path

import pytest

from tutor import db
from tutor.ingest.matriz import (
    EXPECTED_MT_COUNTS,
    import_math_skills,
    parse_math_skills,
    sha256_file,
)

PAGE_A = """MATRIZES DE REFERÊNCIA
ENEM
VOLTAR PARA
O SUMÁRIO
13
Competência de área 1
Construir significados para os números naturais, inteiros,
racionais e reais.
H1 –	Reconhecer, no contexto social, diferentes significados e representações dos
números e operações — naturais, inteiros, racionais ou reais.
H2 –	Identificar padrões numéricos ou princípios de contagem.
MATEMÁTICA E SUAS
TECNOLOGIAS
"""

PAGE_B = """MATRIZES DE REFERÊNCIA
ENEM
14
Competência de área 3
Construir noções de grandezas e medidas.
H10 –	 Identificar relações entre grandezas e unidades de medida.
H11 – 	Utilizar a noção de escalas.
"""

PDF = Path(__file__).resolve().parent.parent / "data" / "raw" / "enem_matriz_de_referencia_v1.pdf"


def test_parse_joins_wrapped_lines_and_drops_page_furniture():
    skills = parse_math_skills([PAGE_A])
    assert [s["codigo"] for s in skills] == ["H1", "H2"]
    assert skills[0]["descricao"] == (
        "Reconhecer, no contexto social, diferentes significados e representações dos "
        "números e operações — naturais, inteiros, racionais ou reais."
    )
    assert "MATEMÁTICA" not in skills[1]["descricao"]
    assert "SUMÁRIO" not in skills[0]["descricao"]


def test_parse_assigns_competence_and_area():
    skills = parse_math_skills([PAGE_A, PAGE_B])
    by_code = {s["codigo"]: s for s in skills}
    assert by_code["H1"]["competencia"] == 1 and by_code["H2"]["competencia"] == 1
    assert by_code["H10"]["competencia"] == 3
    assert all(s["area"] == "MT" for s in skills)


def test_parse_handles_space_variations_after_dash():
    skills = parse_math_skills([PAGE_B])
    assert skills[0]["descricao"] == "Identificar relações entre grandezas e unidades de medida."
    assert skills[1]["descricao"] == "Utilizar a noção de escalas."


def test_parse_empty_text_returns_nothing():
    assert parse_math_skills(["", "texto sem habilidades"]) == []


def test_sha256_file(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    assert sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.skipif(not PDF.exists(), reason="PDF da Matriz não baixado (data/raw)")
def test_real_matriz_has_30_math_skills_in_7_competences():
    conn = db.connect(":memory:")
    db.init_db(conn)
    n = import_math_skills(conn, PDF, accessed_at="2026-12-17")
    assert n == 30
    counts = {
        r["competencia"]: r["n"]
        for r in conn.execute("SELECT competencia, COUNT(*) n FROM skills GROUP BY competencia")
    }
    assert counts == EXPECTED_MT_COUNTS
    codes = [r["codigo"] for r in conn.execute("SELECT codigo FROM skills ORDER BY id")]
    assert codes == [f"H{i}" for i in range(1, 31)]


@pytest.mark.skipif(not PDF.exists(), reason="PDF da Matriz não baixado (data/raw)")
def test_import_is_idempotent_and_source_is_complete():
    conn = db.connect(":memory:")
    db.init_db(conn)
    import_math_skills(conn, PDF, accessed_at="2026-12-17")
    import_math_skills(conn, PDF, accessed_at="2026-12-17")
    assert conn.execute("SELECT COUNT(*) FROM skills").fetchone()[0] == 30
    assert conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 1
    src = conn.execute("SELECT * FROM sources").fetchone()
    assert len(src["file_hash"]) == 64 and "reprodução" in src["license"]
