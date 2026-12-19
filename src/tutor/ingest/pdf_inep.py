"""Extração de questões e gabaritos dos PDFs oficiais do Inep.

Os cadernos têm duas colunas e uma questão pode começar no fim da coluna
esquerda e continuar no topo da direita; algumas páginas (com figuras largas) usam
uma coluna só. Gráficos e tabelas saem embaralhados no texto, por isso cada questão
também vira uma imagem (as colunas são recortadas e empilhadas, e o espaço em branco
é aparado). O texto serve para busca e para separar as alternativas; a imagem é o
que o aluno vê.

A geometria (topo, rodapé, separador das colunas) muda de um ano para outro, então
é detectada em cada PDF em vez de fixada no código.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from pathlib import Path

WIDE_BLOCK = 300.0   # bloco de texto mais largo que isto indica página de coluna única
_HEADING = re.compile(r"(?i)quest[ãa]o\s+(\d+)")
_HEADING_LINE = re.compile(r"(?i)\s*quest[ãa]o\s+\d+\s*")
_ALT_LINE = re.compile(r"^([A-E])\t\s*(.*)$")
_BARE_LETTER = re.compile(r"([A-E])\s*")


# ---------------------------------------------------------------- gabarito
def parse_gabarito_text(text: str) -> dict[int, str]:
    """Lê pares (número, letra). Anulada, ou célula em branco, vira 'ANULADA'."""
    toks = [t.strip() for t in text.split("\n") if t.strip()]
    key: dict[int, str] = {}
    for i, tok in enumerate(toks[:-1]):
        nxt = toks[i + 1]
        if not (tok.isdigit() and 1 <= int(tok) <= 200):
            continue
        if nxt in ("A", "B", "C", "D", "E"):
            key[int(tok)] = nxt
        elif nxt.lower().startswith("anulad"):
            key[int(tok)] = "ANULADA"
        elif nxt.isdigit() and int(nxt) == int(tok) + 1:
            key[int(tok)] = "ANULADA"  # célula do gabarito em branco (visto em 2020)
    return key


_COLORS = ("amarelo", "azul", "branco", "rosa", "cinza", "laranja", "verde")


def parse_booklet_color(text: str) -> str | None:
    """Cor do caderno, escrita no cabeçalho do gabarito (por exemplo, 'Amarelo')."""
    for word in re.findall(r"[A-Za-zÀ-ÿ]+", text):
        if word.lower() in _COLORS:
            return word.lower()
    return None


def read_booklet_color(path: str | Path) -> str | None:
    import pymupdf

    return parse_booklet_color(pymupdf.open(str(path))[0].get_text())


def parse_gabarito_pdf(path: str | Path) -> dict[int, str]:
    import pymupdf

    doc = pymupdf.open(str(path))
    return parse_gabarito_text("\n".join(p.get_text() for p in doc))


# ------------------------------------------------------------------- texto
def _squash(lines: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def parse_question_text(text: str) -> tuple[str, dict[str, str]]:
    """Separa enunciado e alternativas (melhor esforço; a imagem é a referência).

    Formatos vistos: "A\\t" seguido de "A\\t texto" (2023) e "A\\ttexto" numa linha só
    (2024). Se as alternativas forem figuras ou vierem num formato não reconhecido,
    o texto delas fica vazio."""
    lines = [
        ln.rstrip()
        for ln in text.replace("\xa0", " ").split("\n")
        if not _HEADING_LINE.fullmatch(ln)   # remove a linha do título, onde estiver
    ]

    # (letra, início do bloco do marcador, texto na própria linha, linha do texto)
    cand: list[tuple[str, int, str, int]] = []
    pending: int | None = None   # marcador duplicado visto logo antes
    for i, ln in enumerate(lines):
        nxt = _ALT_LINE.match(lines[i + 1]) if i + 1 < len(lines) else None
        bare = _BARE_LETTER.fullmatch(ln)          # "A" (o rstrip tirou o TAB do marcador)
        if bare and nxt and nxt.group(1) == bare.group(1):
            pending = i if pending is None else pending
            continue  # marcador duplicado: vale a linha seguinte
        m = _ALT_LINE.match(ln)
        if not m:
            pending = None
            continue
        if not m.group(2).strip() and nxt and nxt.group(1) == m.group(1):
            pending = i if pending is None else pending
            continue
        cand.append((m.group(1), i if pending is None else pending, m.group(2), i))
        pending = None

    start = None
    for k in range(len(cand)):
        if [c[0] for c in cand[k : k + 5]] == list("ABCDE"):
            start = k  # a última sequência completa A..E (o enunciado pode ter letras soltas)
    if start is None:
        return _squash(lines), {c: "" for c in "ABCDE"}

    chosen = cand[start : start + 5]
    stem = _squash(lines[: chosen[0][1]])
    alts: dict[str, str] = {}
    for n, (letter, _start, inline, line_idx) in enumerate(chosen):
        end = chosen[n + 1][1] if n + 1 < len(chosen) else len(lines)
        alts[letter] = _squash([inline] + lines[line_idx + 1 : end])
    return stem, alts


# ---------------------------------------------------------------- geometria
@dataclass(frozen=True)
class Layout:
    top: float        # primeira linha de conteúdo (abaixo do cabeçalho e da régua)
    bottom: float     # última linha de conteúdo (acima do rodapé)
    left_x1: float    # limite direito da coluna esquerda
    right_x0: float   # limite esquerdo da coluna direita
    mid: float        # metade da página: separa títulos da coluna esquerda e da direita


def _heading_blocks(page) -> list[tuple[float, float, int]]:
    """Títulos 'Questão N' pela linha de texto (em alguns anos o título está fundido
    num bloco com outro texto, como o cabeçalho da seção)."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(sp["text"] for sp in line["spans"])
            if _HEADING_LINE.fullmatch(text):
                n = int(_HEADING.search(text).group(1))
                out.append((line["bbox"][0], line["bbox"][1], n))
    return out


def lay_top_ok(block, top: float) -> bool:
    return block[1] > top - 1.0 and block[1] < 740.0


def detect_layout(doc, first: int, last: int, widen: bool = False) -> Layout:
    """Mede a geometria no próprio documento, olhando as páginas das questões pedidas."""
    pages = [p for p in doc if any(first <= n <= last for _, _, n in _heading_blocks(p))]
    if not pages:
        raise ValueError("nenhuma questão encontrada no intervalo")
    mid = pages[0].rect.width / 2.0

    head_y, right_x, rules, vlines, footers = [], [], [], [], []
    for p in pages:
        heads = [h for h in _heading_blocks(p) if first <= h[2] <= last]
        head_y.append(min(y for _, y, _ in heads))
        right_x += [x for x, _, _ in heads if x >= mid]
        for dr in p.get_drawings():
            r = dr["rect"]
            if r.height < 2 and r.width > 400 and r.y0 < min(head_y) + 5:
                rules.append(r.y1)                      # régua horizontal do topo
            if r.width < 2 and r.height > 300 and mid - 40 < r.x0 < mid + 40:
                vlines.append(r.x0)                     # separador vertical das colunas
        for b in p.get_text("blocks"):
            t = b[4].strip().lower()
            if b[1] > 650 and ("caderno" in t or (t.startswith("enem") and len(t) > 40)):
                footers.append(b[1])                    # rodapé e marca d'água inferior
    first_head = min(head_y)
    top = max(first_head - 4.0, (min(r for r in rules if r < first_head) + 2.0) if any(r < first_head for r in rules) else 0.0)
    bottom = (statistics.median(footers) if footers else p.rect.height - 40.0) - 2.0
    right_x0 = (min(right_x) - 1.5) if right_x else mid + 2.0
    left_x1 = (min(vlines) - 0.8) if vlines else right_x0 - 7.0
    # Em alguns cadernos (2025) o texto justificado da coluna esquerda passa do separador medido: alarga até o fim real do texto,
    # sem entrar na coluna da direita (D41: o recorte cortava a ponta das linhas).
    left_text = [b[2] for p in pages for b in p.get_text("blocks")
                 if b[6] == 0 and lay_top_ok(b, top) and b[0] < mid - 5 and b[2] < mid + 12 and (b[2] - b[0]) < WIDE_BLOCK]
    if widen and left_text:
        left_x1 = max(left_x1, min(max(left_text) + 1.5, right_x0 - 1.0))
    return Layout(top=top, bottom=bottom, left_x1=left_x1, right_x0=right_x0, mid=mid)


# ----------------------------------------------------------------- questões
def question_segments(doc, first: int, last: int, widen: bool = False) -> tuple[dict[int, list], Layout]:
    """Recortes de cada questão `first`..`last`: {número: [(página, retângulo), ...]}, mais a geometria detectada.

    Uma questão pode ocupar o fim de uma coluna e o topo da seguinte; por isso é uma lista de recortes."""
    import pymupdf

    lay = detect_layout(doc, first, last, widen)

    def full_width(page) -> bool:
        """Algumas páginas (com figuras largas) usam uma coluna só, na largura toda."""
        return any(
            b[6] == 0 and lay.top < b[1] < lay.bottom and (b[2] - b[0]) > WIDE_BLOCK
            for b in page.get_text("blocks")
        )

    heads: list[tuple[int, int, float, int]] = []  # (página, coluna, y, número)
    for pno, page in enumerate(doc):
        wide = full_width(page)
        for x, y, n in _heading_blocks(page):
            if first <= n <= last:
                heads.append((pno, 0 if (wide or x < lay.mid) else 1, y, n))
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
                x0, x1 = (20.0, lay.left_x1) if col == 0 else (lay.right_x0, page.rect.width - 20.0)
            col_heads = sorted((y, n) for p, c, y, n in heads if p == pno and c == col)
            lines = [ln["bbox"] for b in page.get_text("dict")["blocks"] if b.get("type") == 0 for ln in b["lines"]]
            cursor = lay.top
            for y, n in col_heads:
                end = y - 2
                # Cadernos apertados (2020): a última linha da questão anterior invade a caixa do título seguinte; sem isto o recorte
                # cortava a metade de baixo dessa linha.
                prev = [ln[3] for ln in lines if x0 - 1 <= ln[0] < x1 and cursor < ln[1] < y - 1]
                if prev and max(prev) > end:
                    end = min(max(prev) - 0.5, y - 0.5)
                if current is not None and end - cursor > 6:
                    segs[current].append((pno, pymupdf.Rect(x0, cursor, x1, end)))
                current, cursor = n, end
                segs.setdefault(n, [])
            if current is not None and lay.bottom - cursor > 6:
                segs[current].append((pno, pymupdf.Rect(x0, cursor, x1, lay.bottom)))
    return segs, lay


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
    segs, _lay = question_segments(doc, first, last, widen=True)      # recorte da imagem: vai até o fim real do texto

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
