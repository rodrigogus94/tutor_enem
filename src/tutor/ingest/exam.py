"""Importação de uma prova do Inep para o banco, com fonte e habilidade.

Cruza três fontes oficiais: o caderno de prova (enunciado e figuras), o gabarito
e a tabela ITENS_PROVA dos microdados (habilidade e parâmetros). Se o gabarito
do PDF divergir do da tabela (fora das questões anuladas), a importação para.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from tutor import db
from tutor.ingest import itens as itens_mod
from tutor.ingest import pdf_inep
from tutor.ingest.matriz import sha256_file

PROVAS_URL = "https://download.inep.gov.br/enem/provas_e_gabaritos"
MICRODADOS_URL = "https://download.inep.gov.br/microdados/microdados_enem_{year}.zip"

# Honesto sobre o que NÃO foi confirmado (ver FONTES.md, seção 2).
LICENSE_UNCONFIRMED = (
    "A CONFIRMAR: as páginas do Inep citam CC BY-ND 3.0 e o Leia-me não traz licença; "
    "uso apenas local, sem redistribuição (ver FONTES.md)"
)


def _get_or_add_source(conn: sqlite3.Connection, rec: dict) -> int:
    row = conn.execute(
        "SELECT id FROM sources WHERE file_hash=? AND locator=?",
        (rec["file_hash"], rec["locator"]),
    ).fetchone()
    return row["id"] if row else db.add_source(conn, rec)


def import_exam(
    conn: sqlite3.Connection, *, year: int, day_pdf: str | Path, key_pdf: str | Path,
    items_csv: str | Path, area: str, first: int, last: int, image_dir: str | Path,
    accessed_at: str, day: int = 2,
) -> dict:
    day_pdf, key_pdf, items_csv = Path(day_pdf), Path(key_pdf), Path(items_csv)

    key_all = pdf_inep.parse_gabarito_pdf(key_pdf)
    missing = [q for q in range(first, last + 1) if q not in key_all]
    if missing:
        raise ValueError(f"gabarito sem as questões {missing}")
    key = {q: key_all[q] for q in range(first, last + 1)}
    co_prova = itens_mod.find_co_prova(
        items_csv, area, key, color=pdf_inep.read_booklet_color(key_pdf)
    )
    rows = itens_mod.read_items(items_csv, area, co_prova, range(first, last + 1))

    questions = pdf_inep.extract_questions(
        day_pdf, first, last, image_dir, image_prefix=f"{year}_{area}"
    )
    if [q["numero"] for q in questions] != list(range(first, last + 1)):
        raise ValueError("questões extraídas não cobrem o intervalo esperado")

    exam_src = _get_or_add_source(conn, {
        "document": f"Enem {year}, prova impressa do {day}º dia ({day_pdf.name})",
        "locator": f"{PROVAS_URL}/{day_pdf.name}",
        "year": year, "license": LICENSE_UNCONFIRMED,
        "accessed_at": accessed_at, "file_hash": sha256_file(day_pdf),
    })
    _get_or_add_source(conn, {
        "document": f"Enem {year}, gabarito do {day}º dia ({key_pdf.name})",
        "locator": f"{PROVAS_URL}/{key_pdf.name}",
        "year": year, "license": LICENSE_UNCONFIRMED,
        "accessed_at": accessed_at, "file_hash": sha256_file(key_pdf),
    })
    _get_or_add_source(conn, {
        "document": f"Microdados do Enem {year}: tabela ITENS_PROVA",
        "locator": f"{MICRODADOS_URL.format(year=year)} (DADOS/{items_csv.name})",
        "year": year, "license": LICENSE_UNCONFIRMED,
        "accessed_at": accessed_at, "file_hash": sha256_file(items_csv),
    })

    report = {
        "co_prova": co_prova, "importadas": 0, "anuladas": [], "sem_parametros": [],
        "alternativas_sem_texto": []
    }
    for q in questions:
        n = q["numero"]
        if key[n] == "ANULADA":
            report["anuladas"].append(n)
            continue
        row = rows[n]
        if row["gabarito"] != key[n]:
            raise ValueError(f"gabarito divergente na questão {n}: PDF {key[n]} x Inep {row['gabarito']}")
        skill = conn.execute(
            "SELECT id FROM skills WHERE area=? AND codigo=?", (area, f"H{row['habilidade']}")
        ).fetchone()
        if skill is None:
            raise ValueError(f"habilidade H{row['habilidade']} da questão {n} não está no banco")
        if row["nu_param_b"] is None:
            report["sem_parametros"].append(n)
        if any(not v for v in q["alternativas"].values()):
            report["alternativas_sem_texto"].append(n)
        exists = conn.execute(
            "SELECT 1 FROM items WHERE ano=? AND area=? AND numero_questao=?", (year, area, n)
        ).fetchone()
        if not exists:
            db.add_item(
                conn,
                {
                    "area": area, "ano": year, "numero_questao": n,
                    "enunciado": q["enunciado"], "alternativas": q["alternativas"],
                    "gabarito": key[n], "imagem_path": f"images/{q['imagem']}",
                    "co_item": row["co_item"], "co_prova": co_prova,
                    "nu_param_a": row["nu_param_a"], "nu_param_b": row["nu_param_b"],
                    "nu_param_c": row["nu_param_c"],
                },
                skill_id=skill["id"], source_id=exam_src,
            )
        report["importadas"] += 1
    return report
