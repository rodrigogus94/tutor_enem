"""Extração das habilidades (H1 a H30) das quatro áreas da Matriz de Referência do Enem (D41; antes só Matemática).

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
    r"MATEM[ÁA]TICA E SUAS|TECNOLOGIAS|LINGUAGENS, C[ÓO]DIGOS E SUAS|CI[ÊE]NCIAS (HUMANAS|DA NATUREZA) E SUAS)$"
)
AREA_ORDER = ("LC", "MT", "CN", "CH")       # a ordem em que as quatro matrizes aparecem no PDF (conferida lendo as páginas)
EXPECTED_COMPETENCES = {"LC": 9, "MT": 7, "CN": 8, "CH": 6}      # nº de competências de área de cada matriz (Matrizes de Referência, 2026)
AREA_TITLES = {"LC": "Linguagens, Códigos e suas Tecnologias", "CH": "Ciências Humanas e suas Tecnologias",
               "CN": "Ciências da Natureza e suas Tecnologias", "MT": "Matemática e suas Tecnologias"}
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
    return parse_skills(pages, "MT")


def parse_skills(pages: list[str], area: str) -> list[dict]:
    """Recebe o texto das páginas de uma área e devolve as habilidades em ordem."""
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
                "area": area,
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


def read_area_pages(pdf_path: str | Path) -> dict[str, tuple[list[str], int, int]]:
    """Separa o PDF nas quatro matrizes. Cada matriz começa numa página com "Competência de área 1" seguida de H1.
    Devolve {área: (textos, 1ª página, última página)}; falha se não achar exatamente quatro."""
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    texts = [p.get_text() for p in doc]
    starts = [i for i, t in enumerate(texts)
              if re.search(r"^Compet[êe]ncia de [áa]rea 1\s*$", t, re.M) and re.search(r"^H1\s*[–—-]", t, re.M)]
    if len(starts) != 4:
        raise ValueError(f"esperava 4 matrizes (uma por área) no PDF e achei {len(starts)} inícios")
    out = {}
    for k, area in enumerate(AREA_ORDER):
        end = starts[k + 1] if k + 1 < 4 else len(texts)
        last = starts[k]
        for j in range(starts[k], end):
            if re.search(r"^Compet[êe]ncia de [áa]rea \d+\s*$", texts[j], re.M) or re.search(r"^H\d+\s*[–—-]", texts[j], re.M):
                last = j
            elif j > starts[k] + 8:
                break
        out[area] = (texts[starts[k]: last + 1], starts[k] + 1, last + 1)
    return out


def check_area_skills(skills: list[dict], area: str) -> None:
    """Sanidade da extração: H1 a H30 em ordem, competências crescentes sem buraco."""
    if [s["codigo"] for s in skills] != [f"H{i}" for i in range(1, 31)]:
        raise ValueError(f"{area}: extração inesperada ({len(skills)} habilidades, códigos fora de H1 a H30)")
    comps = [s["competencia"] for s in skills]
    if comps != sorted(comps) or sorted(set(comps)) != list(range(1, max(comps) + 1)):
        raise ValueError(f"{area}: competências fora de ordem ou com buraco: {sorted(set(comps))}")
    if max(comps) != EXPECTED_COMPETENCES[area]:
        raise ValueError(f"{area}: esperava {EXPECTED_COMPETENCES[area]} competências de área e achei {max(comps)}")
    if any(len(s["descricao"]) < 25 for s in skills):
        raise ValueError(f"{area}: habilidade com texto curto demais; confira o parser")


def import_all_skills(conn: sqlite3.Connection, pdf_path: str | Path, accessed_at: str, areas=AREA_ORDER) -> dict[str, int]:
    """Importa as habilidades das áreas pedidas (padrão: as quatro). Idempotente. Devolve {área: total no banco}."""
    sections = read_area_pages(pdf_path)
    file_hash = sha256_file(pdf_path)
    for area in areas:
        pages, first, last = sections[area]
        skills = parse_skills(pages, area)
        check_area_skills(skills, area)
        if area == "MT":
            counts: dict[int, int] = {}
            for s in skills:
                counts[s["competencia"]] = counts.get(s["competencia"], 0) + 1
            if counts != EXPECTED_MT_COUNTS:
                raise ValueError(f"MT: extração inesperada: {counts}")
        locator = f"{MATRIZ_URL} ({AREA_TITLES[area].split(' e suas')[0]}, páginas {first} a {last} do PDF)"
        row = conn.execute("SELECT id FROM sources WHERE file_hash=? AND locator=?", (file_hash, locator)).fetchone()
        source_id = row["id"] if row else db.add_source(conn, {
            "document": MATRIZ_TITLE, "locator": locator, "year": MATRIZ_YEAR, "license": MATRIZ_LICENSE,
            "accessed_at": accessed_at, "file_hash": file_hash})
        for s in skills:
            if not conn.execute("SELECT 1 FROM skills WHERE area=? AND codigo=?", (s["area"], s["codigo"])).fetchone():
                db.add_skill(conn, s, source_id)
    return {a: conn.execute("SELECT COUNT(*) FROM skills WHERE area=?", (a,)).fetchone()[0] for a in areas}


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
