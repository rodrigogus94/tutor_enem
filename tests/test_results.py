"""Distribuição das alternativas e taxa de acerto a partir dos microdados (CSV sintético)."""
import pytest

from tutor import db
from tutor.ingest.results import ResultsError, aggregate, checksum, import_stats

HEADER = "NU_INSCRICAO;TP_PRESENCA_MT;CO_PROVA_MT;TX_RESPOSTAS_MT;TX_GABARITO_MT;NU_NOTA_MT"
KEY = "ABCDE" * 9                    # 45 posições: 136 = A, 137 = B, ...


def row(presence, prova, answers, key=KEY):
    return f"1;{presence};{prova};{answers};{key};500.0\n"


def csv(*rows):
    return [HEADER + "\n", *rows]


def test_counts_letters_blank_and_double_marking_only_for_present_participants_of_the_wanted_prova():
    right = KEY
    wrong_first = "B" + KEY[1:]            # erra a posição 136
    blank_double = "." + "*" + KEY[2:]      # branco em 136, dupla em 137
    lines = csv(row(1, 1212, right), row(1, 1212, wrong_first), row(1, 1212, blank_double),
                row(0, 1212, right), row(2, 1212, right),            # faltou / eliminado: fora
                row(1, 9999, right),                                  # outra prova: fora
                row(1, 1212, ""), row(1, 1212, "ABC"))               # sem respostas completas: fora
    out = aggregate(lines, {1212: 136})
    p = out["provas"]["1212"]
    assert p["presentes"] == 3 and out["linhas"] == 8
    assert p["posicoes"]["136"] == {"A": 1, "B": 1, "BRANCO": 1}
    assert p["posicoes"]["137"] == {"B": 2, "BRANCO": 1}
    assert p["gabarito_mais_comum"] == KEY


def test_missing_column_is_an_error():
    with pytest.raises(ResultsError, match="coluna ausente"):
        aggregate(["A;B\n", "1;2\n"], {1: 1})


def test_bom_and_trailing_newline_in_header_are_tolerated():
    lines = ["﻿" + HEADER + "\n", row(1, 7, KEY)]
    assert aggregate(lines, {7: 136})["provas"]["7"]["presentes"] == 1


# ---------------------------------------------------------------- importação
SRC = {"document": "Prova (teste)", "locator": "https://x.test/p.pdf", "year": 2023, "license": "A CONFIRMAR",
       "accessed_at": "2026-12-17", "file_hash": "c" * 64}


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    sid = db.add_source(c, SRC)
    skill = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": "H1", "descricao": "d"}, sid)
    for k in range(3):                         # questões 136, 137, 138 da prova 1212
        db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 136 + k, "enunciado": f"q{k}",
                        "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABC"[k], "imagem_path": f"{k}.png",
                        "co_prova": 1212}, skill_id=skill, source_id=sid)
    c.commit()
    return c


def agg(answers_list):
    return aggregate(csv(*[row(1, 1212, a) for a in answers_list]), {1212: 136})


def test_import_writes_distribution_hit_rate_and_a_cited_source(conn):
    data = agg([KEY] * 6 + ["B" + KEY[1:]] * 3 + ["." + KEY[1:]] * 1)       # posição 136: 6 A, 3 B, 1 branco
    r = import_stats(conn, 2023, data, "2026-12-17")
    assert r["participantes"] == 10 and r["questoes"] == 3
    first = conn.execute("SELECT id, taxa_acerto_inep FROM items WHERE numero_questao=136").fetchone()
    assert first["taxa_acerto_inep"] == pytest.approx(0.6)
    dist = {x["alternativa"]: x["n"] for x in conn.execute("SELECT * FROM item_alt_stats WHERE item_id=?", (first["id"],))}
    assert dist == {"A": 6, "B": 3, "C": 0, "D": 0, "E": 0, "BRANCO": 1}
    src = conn.execute("SELECT s.* FROM item_alt_stats a JOIN sources s ON s.id=a.source_id LIMIT 1").fetchone()
    assert src["file_hash"] == checksum(data) and "10 participantes" in src["document"] and src["license"].startswith("A CONFIRMAR")


def test_reimport_replaces_instead_of_duplicating(conn):
    data = agg([KEY] * 4)
    import_stats(conn, 2023, data, "2026-12-17"); import_stats(conn, 2023, data, "2026-12-17")
    assert conn.execute("SELECT COUNT(*) FROM item_alt_stats").fetchone()[0] == 3 * 6


def test_misaligned_positions_are_refused(conn):
    shifted = "BCDEA" * 9                                  # o CSV diz que o gabarito da 136 é B, mas o banco diz A
    data = aggregate(csv(*[row(1, 1212, shifted, key=shifted)] * 3), {1212: 136})
    with pytest.raises(ResultsError, match="desalinhadas"):
        import_stats(conn, 2023, data, "2026-12-17")
    assert conn.execute("SELECT COUNT(*) FROM item_alt_stats").fetchone()[0] == 0


def test_rate_of_zero_or_one_is_not_stored_because_it_breaks_the_rating_formula(conn):
    import_stats(conn, 2023, agg([KEY] * 5), "2026-12-17")           # todos acertam: taxa 1,0
    assert conn.execute("SELECT COUNT(*) FROM items WHERE taxa_acerto_inep IS NOT NULL").fetchone()[0] == 0


def test_missing_prova_in_the_file_is_an_error(conn):
    with pytest.raises(ResultsError, match="nenhum participante"):
        import_stats(conn, 2023, aggregate(csv(row(1, 5555, KEY)), {1212: 136}), "2026-12-17")


# ------------------------------------------------------------- Deflate64 (ZIP de 2025)
def test_deflate64_stream_is_split_into_lines_across_chunk_boundaries():
    inflate64 = pytest.importorskip("inflate64")
    import struct
    from types import SimpleNamespace

    from tutor.ingest.remote_zip import RangeFile
    from tutor.ingest.results import inflate64_lines

    payload = ("".join(f"linha;{i};ç\n" for i in range(5000)) + "sem quebra no fim").encode("latin-1")
    deflater = inflate64.Deflater()
    comp = deflater.deflate(payload) + deflater.flush()
    name = b"RESULTADOS.csv"
    local = b"PK\x03\x04" + b"\x00" * 22 + struct.pack("<HH", len(name), 0) + name
    blob = b"xx" + local + comp                           # 2 bytes de lixo antes: header_offset = 2
    rf = RangeFile(len(blob), lambda a, b: blob[a:b + 1], block=64)
    info = SimpleNamespace(header_offset=2, compress_size=len(comp))
    lines = list(inflate64_lines(rf, info, chunk=100))
    assert len(lines) == 5001 and lines[0] == "linha;0;ç\n" and lines[-1] == "sem quebra no fim\n"
    assert "".join(lines).encode("latin-1").rstrip(b"\n") == payload.rstrip(b"\n")
