"""Critérios oficiais da redação do Enem, lidos da Cartilha do Participante (Inep).

A cartilha traz, para cada uma das cinco competências, os seis níveis de desempenho
(200, 160, 120, 80, 40 e 0 pontos) com o texto oficial. O texto é reproduzido sem alteração
(a ficha técnica permite reprodução citando a fonte) e é a base da autoavaliação e das
leituras por IA. Nada aqui é escrito por modelo.
"""
from __future__ import annotations

import re
from pathlib import Path

LEVELS = (200, 160, 120, 80, 40, 0)
_NOISE = re.compile(r"^(\d{1,3}|REDAÇÃO DO ENEM \d{4}\s*|CARTILHA DO PARTICIPANTE\s*)$")
_LEVEL = re.compile(r"^(200|160|120|80|40) pontos$|^0 ponto$")
_SECTION = re.compile(r"^1\.([1-5])\s+COMPETÊNCIA ([1-5])\s*$")
_COVER = re.compile(r"^Competência ([1-5])\s*$")


class CriteriaError(ValueError):
    pass


def _clean(line: str) -> str:
    return line.replace("\xa0", " ").rstrip()


def parse_cover_titles(text: str) -> dict[int, str]:
    """Os títulos oficiais das competências (quadro 'Como a redação será avaliada?')."""
    titles: dict[int, list[str]] = {}
    current = None
    for raw in text.split("\n"):
        line = _clean(raw).strip()
        m = _COVER.match(line)
        if m:
            current = int(m.group(1))
            titles.setdefault(current, [])
            continue
        if current is None:
            continue
        if not line or line.startswith(("COMO SERÁ", "QUEM VAI", "COMO A")) or _LEVEL.match(line):
            current = None
            continue
        titles[current].append(line)
    return {k: re.sub(r"\s+", " ", " ".join(v)).strip() for k, v in titles.items() if v}


def parse_levels(pages: list[str]) -> dict[int, dict]:
    """{competência: {"pagina": n, "niveis": {200: texto, ...}}} a partir das páginas da cartilha."""
    section: int | None = None
    out: dict[int, dict] = {}
    level: int | None = None
    buf: list[str] = []

    def flush() -> None:
        nonlocal level, buf
        if section is not None and level is not None:
            text = re.sub(r"\s+", " ", " ".join(buf)).strip()
            out[section]["niveis"][level] = text
        level, buf = None, []

    for pno, page in enumerate(pages, 1):
        for raw in page.split("\n"):
            line = _clean(raw).strip()
            m = _SECTION.match(line)
            if m:
                flush()
                section = int(m.group(2))
                out.setdefault(section, {"pagina": None, "niveis": {}})
                continue
            if section is None:
                continue
            lm = _LEVEL.match(line)
            if lm:
                flush()
                level = 0 if line.startswith("0 ponto") else int(lm.group(1))
                if out[section]["pagina"] is None:
                    out[section]["pagina"] = pno
                continue
            if level is None or _NOISE.match(line) or not line:
                continue
            if line.startswith(("FICA ATENTO", "IMPORTANTE")):   # quadro de aviso, não faz parte do nível
                flush()
                continue
            if re.match(r"^1\.\d+\s", line) or line.isupper() and len(line) > 12 and line[0].isdigit():
                flush()                      # começou outra seção (por exemplo, 1.6 RECOMENDAÇÕES GERAIS)
                section = None
                continue
            buf.append(line)
        # um nível pode continuar na página seguinte: não fecha no fim da página
    flush()
    return out


def build_criteria(pages: list[str]) -> dict:
    levels = parse_levels(pages)
    titles = parse_cover_titles("\n".join(pages))
    problems = []
    for n in range(1, 6):
        got = levels.get(n, {}).get("niveis", {})
        missing = [lv for lv in LEVELS if not got.get(lv)]
        if missing:
            problems.append(f"competência {n}: faltam os níveis {missing}")
        if n not in titles:
            problems.append(f"competência {n}: título não encontrado")
    if problems:
        raise CriteriaError("; ".join(problems))
    return {str(n): {"titulo": titles[n], "pagina_pdf": levels[n]["pagina"],
                     "niveis": {str(lv): levels[n]["niveis"][lv] for lv in LEVELS}} for n in range(1, 6)}


def read_pdf_pages(path: str | Path) -> list[str]:
    import pymupdf

    return [p.get_text() for p in pymupdf.open(str(path))]
