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


# ------------------------------------------------------------------ orientações
_BULLET = re.compile(r"^[•·]\s*")
_SENT_END = re.compile(r"(?<=[.!?:;])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ•])")
MAX_PASSAGE = 700


def _is_noise(line: str) -> bool:
    return bool(_NOISE.match(line)) or line.startswith(("=== ",))


def parse_zero_situations(pages: list[str]) -> list[dict]:
    """A lista oficial de razões para nota 0 (cada marcador da Cartilha vira um item)."""
    for pno, page in enumerate(pages, 1):
        if "QUAIS AS RAZÕES PARA SE ATRIBUIR NOTA 0" not in page:
            continue
        lines = page.split("\n")
        start = next(i for i, ln in enumerate(lines) if "QUAIS AS RAZÕES PARA SE ATRIBUIR NOTA 0" in ln)
        items: list[str] = []
        for raw in lines[start + 2:]:
            line = _clean(raw).strip()
            if line.startswith("IMPORTANTE"):
                break
            if _is_noise(line) or not line:
                continue
            if _BULLET.match(line):
                items.append(_BULLET.sub("", line))
            elif items:
                items[-1] += " " + line
        if len(items) >= 8:
            return [{"numero": i, "texto": re.sub(r"\s+", " ", t).strip(), "pagina_pdf": pno}
                    for i, t in enumerate(items, 1)]
    raise CriteriaError("lista de situações de nota zero não encontrada")


def parse_guidance(pages: list[str], levels: dict[int, dict]) -> dict[int, list[dict]]:
    """Texto explicativo de cada competência (seções 1.1 a 1.5), em trechos de até ~700 caracteres,
    sem os quadros de níveis (que já estão em `criterios`). Cada trecho guarda a página do PDF."""
    sections: dict[int, list[tuple[int, str]]] = {}
    section: int | None = None
    for pno, page in enumerate(pages, 1):
        for raw in page.split("\n"):
            line = _clean(raw).strip()
            m = _SECTION.match(line)
            if m:
                section = int(m.group(2))
                sections.setdefault(section, [])
                continue
            if section is None:
                continue
            if re.match(r"^1\.6\s", line):
                section = None
                continue
            if line and not _is_noise(line) and not _LEVEL.match(line):
                sections[section].append((pno, line))
    out: dict[int, list[dict]] = {}
    for n, lines in sections.items():
        text = ""
        marks: list[tuple[int, int]] = []          # (posição no texto, página)
        for pno, line in lines:
            marks.append((len(text), pno))
            text += line + " "
        text = re.sub(r"\s+", " ", text)
        # (as posições mudam ao normalizar; recalculamos pela proporção só para a página aproximada)
        for desc in levels.get(n, {}).get("niveis", {}).values():
            text = text.replace(desc, " ")
        text = re.sub(r"\b(?:200|160|120|80|40) pontos\b|\b0 ponto\b", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        sentences = [s.strip() for s in _SENT_END.split(text) if s.strip()]
        passages, cur = [], ""
        for s in sentences:
            if cur and len(cur) + len(s) + 1 > MAX_PASSAGE:
                passages.append(cur)
                cur = s
            else:
                cur = (cur + " " + s).strip()
        if cur:
            passages.append(cur)
        total = max(1, len(text))
        first_page, last_page = lines[0][0], lines[-1][0]
        pos = 0
        out[n] = []
        for p in passages:
            page_est = first_page + round((last_page - first_page) * pos / total)
            out[n].append({"pagina_pdf": page_est, "texto": p})
            pos += len(p) + 1
    return out


def find_rules(pages: list[str]) -> list[dict]:
    """Frases oficiais com regras que o app aplica em código (para citar a origem)."""
    wanted = {
        "tangenciamento": "impedindo que a redação receba nota acima de 40 pontos em todas essas competências",
        "fuga_tipo": "ela não será avaliada em nenhuma das competências",
        "copia": "linhas com cópia aquelas compostas, integral ou parcialmente",
    }
    out = []
    flat = []
    for pno, page in enumerate(pages, 1):
        kept = [ln for ln in (_clean(x).strip() for x in page.split(chr(10))) if ln and not _is_noise(ln)]
        flat.append((pno, re.sub(r"\s+", " ", " ".join(kept))))
    for key, needle in wanted.items():
        for pno, text in flat:
            i = text.find(needle)
            if i >= 0:
                prev = text.rfind(". ", 0, i)
                start = prev + 2 if prev >= 0 else 0
                end = text.find(". ", i)
                sentence = text[start:(end + 1 if end > 0 else len(text))].strip()
                sentence = re.sub(r"^(?:IMPORTANTE!|FICA ATENTO!)\s*", "", sentence)
                out.append({"regra": key, "pagina_pdf": pno, "texto": sentence})
                break
        else:
            raise CriteriaError(f"regra não encontrada na Cartilha: {key}")
    return out
