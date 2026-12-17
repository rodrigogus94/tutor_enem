"""Extração das 30 habilidades de Matemática da Matriz de Referência do Enem.

Fonte: PDF oficial do Inep. A ficha técnica do PDF (p. 4) diz: "É permitida a
reprodução total ou parcial desta publicação, desde que citada a fonte."
Por isso o texto das habilidades pode ser reproduzido, sempre com a fonte.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from pathlib import Path

from tutor import db

MATRIZ_URL = "https://download.inep.gov.br/enem/outros_documentos/enem_matriz_de_referencia_v1.pdf"
MATRIZ_TITLE = "Matrizes de Referência do Enem (Inep/MEC, 2026)"
MATRIZ_YEAR = 2026
MATRIZ_LICENSE = (
    "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte "
    "(Inep, ficha técnica, p. 4 do PDF)"
)

# Habilidades de Matemática por competência de área (H1 a H30).
EXPECTED_MT_COUNTS = {1: 5, 2: 4, 3: 5, 4: 4, 5: 5, 6: 3, 7: 4}

_FURNITURE = re.compile(
    r"^(MATRIZES DE REFER[ÊE]NCIAS?|ENEM|VOLTAR PARA|O SUM[ÁA]RIO|\d{1,3}|"
    r"MATEM[ÁA]TICA E SUAS|TECNOLOGIAS)$"
)
_COMPETENCE = re.compile(r"^Compet[êe]ncia de [áa]rea (\d+)\s*$")
_SKILL = re.compile(r"^H(\d+)\s*[–—-]\s*(.*)$")


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_math_skills(pages: list[str]) -> list[dict]:
    """Recebe o texto das páginas de Matemática e devolve as habilidades em ordem."""
    skills: list[dict] = []
    competencia: int | None = None
    current: dict | None = None
    for line in "\n".join(pages).replace("\t", " ").splitlines():
        line = line.strip()
        if not line or _FURNITURE.match(line):
            continue
        m = _COMPETENCE.match(line)
        if m:
            competencia, current = int(m.group(1)), None
            continue
        m = _SKILL.match(line)
        if m and competencia is not None:
            current = {
                "area": "MT",
                "competencia": competencia,
                "codigo": f"H{int(m.group(1))}",
                "descricao": m.group(2).strip(),
            }
            skills.append(current)
            continue
        if current is not None:
            current["descricao"] += " " + line
    for s in skills:
        s["descricao"] = re.sub(r"\s+", " ", s["descricao"]).strip()
    return skills


def read_math_pages(pdf_path: str | Path) -> tuple[list[str], int, int]:
    """Localiza as páginas de Matemática no PDF. Devolve (textos, 1ª página, última página)."""
    import pymupdf  # importado aqui para o resto do app não exigir o pacote

    doc = pymupdf.open(str(pdf_path))
    texts = [p.get_text() for p in doc]
    start = next(
        (i for i, t in enumerate(texts) if "Construir significados para os números" in t), None
    )
    if start is None:
        raise ValueError("Páginas de Matemática não encontradas no PDF")
    end = start
    while end < len(texts) - 1 and not re.search(r"^H30\b", texts[end], re.M) and end - start < 6:
        end += 1
    return texts[start : end + 1], start + 1, end + 1


def import_math_skills(
    conn: sqlite3.Connection, pdf_path: str | Path, accessed_at: str
) -> int:
    """Importa as habilidades de Matemática como `skills`. Idempotente."""
    pages, first, last = read_math_pages(pdf_path)
    skills = parse_math_skills(pages)
    counts: dict[int, int] = {}
    for s in skills:
        counts[s["competencia"]] = counts.get(s["competencia"], 0) + 1
    if counts != EXPECTED_MT_COUNTS or [s["codigo"] for s in skills] != [
        f"H{i}" for i in range(1, 31)
    ]:
        raise ValueError(f"Extração inesperada: {counts}; confira o PDF e o parser")

    locator = f"{MATRIZ_URL} (Matemática, páginas {first} a {last} do PDF)"
    file_hash = sha256_file(pdf_path)
    row = conn.execute(
        "SELECT id FROM sources WHERE file_hash=? AND locator=?", (file_hash, locator)
    ).fetchone()
    source_id = row["id"] if row else db.add_source(
        conn,
        {
            "document": MATRIZ_TITLE,
            "locator": locator,
            "year": MATRIZ_YEAR,
            "license": MATRIZ_LICENSE,
            "accessed_at": accessed_at,
            "file_hash": file_hash,
        },
    )
    for s in skills:
        exists = conn.execute(
            "SELECT 1 FROM skills WHERE area=? AND codigo=?", (s["area"], s["codigo"])
        ).fetchone()
        if not exists:
            db.add_skill(conn, s, source_id)
    return conn.execute("SELECT COUNT(*) FROM skills WHERE area='MT'").fetchone()[0]
