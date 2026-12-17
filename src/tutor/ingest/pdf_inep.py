"""Extração de questões e gabaritos dos PDFs oficiais do Inep.

Os cadernos têm duas colunas e uma questão pode começar no fim da coluna
esquerda e continuar no topo da direita. Gráficos e tabelas saem embaralhados no
texto, por isso cada questão também vira uma imagem (as colunas são recortadas e
empilhadas, e o espaço em branco é aparado). O texto serve para busca e para
separar as alternativas; a imagem é o que o aluno vê.
"""
from __future__ import annotations

import re
from pathlib import Path

MID_X = 283.0       # divisa entre as duas colunas, em pontos
LEFT_COL_X1 = 281.3   # o texto da coluna esquerda termina em 280,5; o separador fica em 282
RIGHT_COL_X0 = 285.8  # o texto da coluna direita começa em 286,7; o separador fica em 285
TOP_Y = 61.0        # abaixo da régua do cabeçalho (y = 56,7); o 1º título fica em y = 64,8
BOTTOM_Y = 737.0    # acima do rodapé (número da página e cabeçalho)
WIDE_BLOCK = 300.0  # bloco de texto mais largo que isto indica página de coluna única
_HEADING = re.compile(r"QUESTÃO\s+(\d+)")


def parse_gabarito_text(text: str) -> dict[int, str]:
    """Lê pares (número, letra) do texto do gabarito. Anulada vira 'ANULADA'."""
    toks = [t.strip() for t in text.split("\n") if t.strip()]
    key: dict[int, str] = {}
    for i, tok in enumerate(toks[:-1]):
        nxt = toks[i + 1]
        if tok.isdigit() and 1 <= int(tok) <= 200:
            if nxt in ("A", "B", "C", "D", "E"):
                key[int(tok)] = nxt
            elif nxt.lower().startswith("anulad"):
                key[int(tok)] = "ANULADA"
    return key


def parse_gabarito_pdf(path: str | Path) -> dict[int, str]:
    import pymupdf

    doc = pymupdf.open(str(path))
    return parse_gabarito_text("\n".join(p.get_text() for p in doc))


def _squash(lines: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def parse_question_text(text: str) -> tuple[str, dict[str, str]]:
    """Separa enunciado e alternativas. As alternativas aparecem como duas linhas
    por letra ("A\\t" e depois "A\\t texto"). Se forem figuras, o texto fica vazio."""
    lines = [ln.rstrip() for ln in text.replace("\xa0", " ").split("\n")]
    if lines and _HEADING.match(lines[0].strip()):
        lines = lines[1:]

    markers: list[tuple[str, int]] = []  # (letra, índice da linha-marcador)
    for i in range(len(lines) - 1):
        m = re.fullmatch(r"([A-E])\s*", lines[i].replace("\t", " ").strip())
        if m and re.match(rf"^{m.group(1)}\t", lines[i + 1]):
            markers.append((m.group(1), i))

    # usa a última sequência completa A..E (o enunciado pode ter letras soltas)
    start = None
    for k in range(len(markers)):
        if [letter for letter, _ in markers[k : k + 5]] == list("ABCDE"):
            start = k
    if start is None:
        return _squash(lines), {c: "" for c in "ABCDE"}

    chosen = markers[start : start + 5]
    stem = _squash(lines[: chosen[0][1]])
    alts: dict[str, str] = {}
    for n, (letter, idx) in enumerate(chosen):
        end = chosen[n + 1][1] if n + 1 < len(chosen) else len(lines)
        body = lines[idx + 1 : end]
        first = re.sub(rf"^{letter}\t\s*", "", body[0]) if body else ""
        alts[letter] = _squash([first] + body[1:])
    return stem, alts


def extract_questions(
    pdf_path: str | Path, first: int, last: int, image_dir: str | Path,
    image_prefix: str, zoom: float = 2.0,
) -> list[dict]:
    """Extrai as questões `first`..`last`: texto, alternativas e imagem (PNG)."""
    import numpy as np
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    image_dir = Path(image_dir)
    image_dir.mkdir(parents=True, exist_ok=True)

    def full_width(page) -> bool:
        """Algumas páginas (com figuras largas) usam uma coluna só, na largura toda."""
        return any(
            b[6] == 0 and TOP_Y < b[1] < BOTTOM_Y and (b[2] - b[0]) > WIDE_BLOCK
            for b in page.get_text("blocks")
        )

    heads: list[tuple[int, int, float, int]] = []  # (página, coluna, y, número)
    for pno, page in enumerate(doc):
        wide = full_width(page)
        for b in page.get_text("blocks"):
            m = _HEADING.match(b[4].strip())
            if m and first <= int(m.group(1)) <= last:
                col = 0 if (wide or b[0] < MID_X) else 1
                heads.append((pno, col, b[1], int(m.group(1))))
    if not heads:
        raise ValueError("nenhuma questão encontrada no intervalo")
    page_of = {n: p for p, _, _, n in heads}
    last_page = page_of.get(last, max(p for p, _, _, _ in heads))
    first_page = min(p for p, _, _, _ in heads)

    # segmentos por questão: lista de (página, retângulo)
    segs: dict[int, list[tuple[int, pymupdf.Rect]]] = {}
    current: int | None = None
    for pno in range(first_page, last_page + 1):
        page = doc[pno]
        wide = full_width(page)
        for col in ((0,) if wide else (0, 1)):
            if wide:
                x0, x1 = 20.0, page.rect.width - 20.0
            else:
                x0, x1 = (
                    (20.0, LEFT_COL_X1) if col == 0 else (RIGHT_COL_X0, page.rect.width - 20.0)
                )
            col_heads = sorted((y, n) for p, c, y, n in heads if p == pno and c == col)
            cursor = TOP_Y
            for y, n in col_heads:
                if current is not None and y - 2 - cursor > 6:
                    segs[current].append((pno, pymupdf.Rect(x0, cursor, x1, y - 2)))
                current, cursor = n, y - 2
                segs.setdefault(n, [])
            if current is not None and BOTTOM_Y - cursor > 6:
                segs[current].append((pno, pymupdf.Rect(x0, cursor, x1, BOTTOM_Y)))

    out: list[dict] = []
    for n in sorted(segs):
        parts = segs[n]
        text = "\n".join(doc[p].get_text("text", clip=r) for p, r in parts)
        stem, alts = parse_question_text(text)

        width = max(r.width for _, r in parts)
        height = sum(r.height for _, r in parts)
        tmp = pymupdf.open()
        tpage = tmp.new_page(width=width, height=height)
        y = 0.0
        for p, r in parts:
            tpage.show_pdf_page(pymupdf.Rect(0, y, r.width, y + r.height), doc, p, clip=r)
            y += r.height
        pix = tpage.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        mask = (arr < 245).any(axis=2)
        rows, cols = np.where(mask.any(axis=1))[0], np.where(mask.any(axis=0))[0]
        if len(rows) == 0:
            raise ValueError(f"questão {n} sem conteúdo visível")
        pad = 8
        y0, y1 = int(max(0, rows[0] - pad)), int(min(pix.height, rows[-1] + pad + 1))
        x0, x1 = int(max(0, cols[0] - pad)), int(min(pix.width, cols[-1] + pad + 1))
        cropped = pymupdf.Pixmap(
            pymupdf.csRGB, x1 - x0, y1 - y0, arr[y0:y1, x0:x1, :3].tobytes(), False
        )
        name = f"{image_prefix}_{n}.png"
        cropped.save(str(image_dir / name))
        out.append({"numero": n, "enunciado": stem, "alternativas": alts, "imagem": name})
    return out
