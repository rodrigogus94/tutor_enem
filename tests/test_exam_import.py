"""Testes da importação de provas: gabarito, questões, alternativas e itens do Inep."""
from pathlib import Path

import pytest

from tutor import db
from tutor.ingest import itens as itens_mod
from tutor.ingest import pdf_inep

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
PV = RAW / "2023_PV_impresso_D2_CD5.pdf"
GB = RAW / "2023_GB_impresso_D2_CD5.pdf"
CSV = RAW / "microdados_2023" / "ITENS_PROVA_2023.csv"
have_files = pytest.mark.skipif(
    not (PV.exists() and GB.exists() and CSV.exists()), reason="arquivos do Inep não baixados"
)

SAMPLE = (
    "QUESTÃO 144\t\n"
    "O gerente de uma fábrica pretende comparar\n"
    "as vendas.\n"
    "Em qual mês o produto II parou de ser produzido?\n"
    "A\t\nA\t Junho.\n"
    "B\t\nB\t Julho.\n"
    "C\t\nC\t Agosto com um texto\nque quebra a linha.\n"
    "D\t\nD\t Setembro.\n"
    "E\t\nE\t Outubro.\n"
)


def test_parse_question_text_splits_stem_and_alternatives():
    stem, alts = pdf_inep.parse_question_text(SAMPLE)
    assert stem == (
        "O gerente de uma fábrica pretende comparar as vendas. "
        "Em qual mês o produto II parou de ser produzido?"
    )
    assert list(alts) == ["A", "B", "C", "D", "E"]
    assert alts["A"] == "Junho." and alts["C"] == "Agosto com um texto que quebra a linha."


def test_parse_question_text_without_text_alternatives_returns_empty_strings():
    stem, alts = pdf_inep.parse_question_text("QUESTÃO 150\nObserve a figura.\nQual é a área?\n")
    assert stem.startswith("Observe a figura.")
    assert alts == {k: "" for k in "ABCDE"}


def test_parse_gabarito_tokens():
    text = "QUESTÃO\nGABARITO\n136\nD\n137\nC\n177\nAnulado\n178\nE\n"
    assert pdf_inep.parse_gabarito_text(text) == {136: "D", 137: "C", 177: "ANULADA", 178: "E"}


def test_find_co_prova_and_rows(tmp_path):
    csv_path = tmp_path / "itens.csv"
    header = "CO_POSICAO;SG_AREA;CO_ITEM;TX_GABARITO;CO_HABILIDADE;IN_ITEM_ABAN;TX_MOTIVO_ABAN;NU_PARAM_A;NU_PARAM_B;NU_PARAM_C;TX_COR;CO_PROVA;TP_LINGUA;IN_ITEM_ADAPTADO\n"
    rows = [
        "1;MT;10;A;3;0;;1.1;0.2;0.15;AMARELA;1212;;0",
        "2;MT;11;B;5;0;;1.2;0.3;0.16;AMARELA;1212;;0",
        "3;MT;12;X;7;1;Exclusão pedagógica;;;;AMARELA;1212;;0",
        "1;MT;20;E;3;0;;1.1;0.2;0.15;AMARELA;9999;;0",
        "2;MT;21;E;5;0;;1.2;0.3;0.16;AMARELA;9999;;0",
        "3;MT;22;E;7;0;;1.2;0.3;0.16;AMARELA;9999;;0",
    ]
    csv_path.write_text(header + "\n".join(rows) + "\n", encoding="latin-1")
    key = {1: "A", 2: "B", 3: "ANULADA"}
    co = itens_mod.find_co_prova(csv_path, "MT", key)
    assert co == 1212
    got = itens_mod.read_items(csv_path, "MT", co)
    assert got[1]["co_item"] == 10 and got[1]["habilidade"] == 3
    assert got[1]["nu_param_b"] == pytest.approx(0.2)
    assert got[3]["nu_param_b"] is None and got[3]["abandonado"] is True


def test_find_co_prova_rejects_ambiguity_or_mismatch(tmp_path):
    csv_path = tmp_path / "itens.csv"
    header = "CO_POSICAO;SG_AREA;CO_ITEM;TX_GABARITO;CO_HABILIDADE;IN_ITEM_ABAN;TX_MOTIVO_ABAN;NU_PARAM_A;NU_PARAM_B;NU_PARAM_C;TX_COR;CO_PROVA;TP_LINGUA;IN_ITEM_ADAPTADO\n"
    csv_path.write_text(header + "1;MT;10;E;3;0;;1;1;1;AMARELA;1212;;0\n", encoding="latin-1")
    with pytest.raises(ValueError):
        itens_mod.find_co_prova(csv_path, "MT", {1: "A"})


@have_files
def test_real_gabarito_matches_inep_items_except_annulled():
    key = pdf_inep.parse_gabarito_pdf(GB)
    assert all(q in key for q in range(136, 181))
    assert key[177] == "ANULADA"
    co = itens_mod.find_co_prova(CSV, "MT", {q: key[q] for q in range(136, 181)})
    assert co == 1212
    rows = itens_mod.read_items(CSV, "MT", co)
    for q in range(136, 181):
        if key[q] != "ANULADA":
            assert rows[q]["gabarito"] == key[q], q


@have_files
def test_real_exam_extracts_45_questions_with_images(tmp_path):
    qs = pdf_inep.extract_questions(PV, first=136, last=180, image_dir=tmp_path, image_prefix="t")
    assert [q["numero"] for q in qs] == list(range(136, 181))
    for q in qs:
        assert (tmp_path / q["imagem"]).stat().st_size > 1500, q["numero"]
        assert len(q["enunciado"]) > 20, q["numero"]
        assert set(q["alternativas"]) == set("ABCDE")
    with_text = sum(all(v.strip() for v in q["alternativas"].values()) for q in qs)
    assert with_text >= 35  # as demais têm alternativas em figura (a imagem da questão cobre)


@have_files
def test_full_width_pages_are_not_cut_in_columns(tmp_path):
    """Páginas de coluna única (como a 31, com as questões 179 e 180) saem inteiras."""
    import pymupdf

    qs = {q["numero"]: q for q in pdf_inep.extract_questions(PV, 136, 180, tmp_path, "t")}
    assert "ingresso" in qs[179]["enunciado"] and "poltrona" in qs[179]["enunciado"]
    assert "tíquetes" in qs[180]["enunciado"] and "cartela de tíquetes vermelhos" in qs[180]["enunciado"]
    assert qs[180]["alternativas"]["A"] == "4,68" and qs[180]["alternativas"]["E"] == "10,65"
    # a questão 180 não pode carregar pedaços de outra: altura moderada e largura total
    pix = pymupdf.Pixmap(str(tmp_path / qs[180]["imagem"]))
    assert pix.width > 900 and pix.height < 450
    # nenhuma questão pode ter enunciado de outra dentro
    for n, q in qs.items():
        assert q["enunciado"].count("QUESTÃO") == 0, n


@have_files
def test_import_exam_end_to_end(tmp_path):
    from tutor.ingest.matriz import import_math_skills
    from tutor.ingest.exam import import_exam

    conn = db.connect(":memory:")
    db.init_db(conn)
    matriz = RAW / "enem_matriz_de_referencia_v1.pdf"
    if not matriz.exists():
        pytest.skip("Matriz não baixada")
    import_math_skills(conn, matriz, accessed_at="2026-12-17")
    report = import_exam(
        conn, year=2023, day_pdf=PV, key_pdf=GB, items_csv=CSV, area="MT",
        first=136, last=180, image_dir=tmp_path, accessed_at="2026-12-17",
    )
    assert report["importadas"] == 44
    assert report["anuladas"] == [177]
    n = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    assert n == 44
    # toda questão tem habilidade da Matriz, fonte e imagem
    bad = conn.execute(
        "SELECT COUNT(*) FROM items WHERE skill_id IS NULL OR source_id IS NULL OR imagem_path IS NULL"
    ).fetchone()[0]
    assert bad == 0
    # reimportar não duplica
    import_exam(
        conn, year=2023, day_pdf=PV, key_pdf=GB, items_csv=CSV, area="MT",
        first=136, last=180, image_dir=tmp_path, accessed_at="2026-12-17",
    )
    assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 44
    # item abandonado na calibração fica sem parâmetros, mas com gabarito
    row = conn.execute("SELECT gabarito, nu_param_b FROM items WHERE numero_questao=170").fetchone()
    assert row["gabarito"] == "D" and row["nu_param_b"] is None
