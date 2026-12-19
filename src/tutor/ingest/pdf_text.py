"""Questão do Inep como texto estruturado (enunciado, alternativas, figuras), a partir do PDF oficial.

Para que serve: mostrar a questão como texto na página, em vez de só como imagem. Não usa OCR: lê o texto do
PDF com a posição de cada trecho, reconstrói expoentes e índices (trechos menores e deslocados), separa as
alternativas pelo marcador A a E (letra em círculo, fonte própria do caderno) e recorta cada figura como imagem,
na posição em que aparece. O que o PDF traz como desenho ou imagem (gráficos, tabelas, fórmulas desenhadas)
continua imagem: isso NÃO é OCR e não vira texto.

Limites conhecidos: frações e raízes desenhadas com traços não são reconstruídas (a questão é marcada para
cair na imagem completa); fórmulas em imagem ficam como imagem. Quando a separação em alternativas falha,
`alternativas_ok` fica falso e a tela deve usar a imagem completa da questão.

Uso local, para estudo: o texto das provas segue a regra D26 (não vai ao repositório público nem à demo pública).
"""
from __future__ import annotations

import html
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

_HEADING_LINE = re.compile(r"(?i)\s*quest[ãa]o\s+\d+\s*")
_LIGADURA = re.compile(r"(?<![A-Za-zÀ-ÿ])(ffi|ffl|fi|fl|ff)\s(?=[a-zà-ú])|(?<=[A-Za-zÀ-ÿ])(ffi|ffl|fi|fl|ff)\s(?=[a-zà-ú])")
_ROTULO_NUMERICO = re.compile(r"^[\s\d−\-.,%R$A-E]+$")
_LEGENDA = re.compile(r"(?i)^(figura|gráfico|grafico|tabela|quadro|fonte|ilustração)\b")
# Caracteres que só aparecem quando a fonte do PDF tem mapeamento quebrado (símbolos de fórmula ou acentos trocados).
_SUSPEITO = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f†‡§£¢¥¤¦¨¬ß¶ÜÝÞ¿¡ðþ\ufffd\ue000-\uf8ff]")
_MARKER_FONT = "Bundesbahn"          # fonte da letra em círculo (A a E) nos cadernos de 2020 a 2025
INLINE_IMG_MAX_H = 34.0              # imagem mais baixa que isto (em pontos) e dentro de uma linha é fórmula em linha
INLINE_IMG_MAX_W = 220.0
FIG_MIN_W, FIG_MIN_H = 30.0, 22.0    # desenho menor que isto não é figura (traço, ponto, barra de fração)


@dataclass
class Item:
    """Um pedaço do conteúdo da questão, em ordem de leitura: linha de texto ou figura."""
    kind: str                    # "linha" | "figura"
    y0: float
    y1: float
    x0: float
    x1: float
    spans: list = field(default_factory=list)       # só linha: [(texto, tamanho, origem_y, itálico, x0, fonte)]
    page: int = 0
    file: str | None = None                          # só figura: nome do PNG
    inline_imgs: list = field(default_factory=list)  # figuras pequenas dentro da linha: [(x0, nome)]
    marcador: str | None = None                      # letra A a E, se a linha começa com o marcador da alternativa
    vertical: bool = False                           # texto girado (título do eixo y)
    corte: bool = False                              # recorte de fórmula que parece cortado (ver _collect_items)
    formula: bool = False                            # figura que é uma equação recortada (mostrada no tamanho do texto)
    chave: float = 0.0                               # posição vertical para ordenar (linha de base)


def _plain(item: Item) -> str:
    return "".join(s[0] for s in item.spans).replace(" ", " ")


def _base_size(items: list[Item]) -> float:
    sizes = [s[1] for it in items if it.kind == "linha" for s in it.spans for _ in range(max(1, len(s[0].strip())))]
    return statistics.median(sizes) if sizes else 10.0


def _line_html(item: Item, base: float) -> str:
    """HTML de uma linha: expoente em <sup>, índice em <sub>, itálico em <i>, figuras pequenas no lugar."""
    normais = [s[2] for s in item.spans if s[1] >= 0.85 * base and s[0].strip()]
    baseline = statistics.median(normais) if normais else (item.spans[0][2] if item.spans else 0.0)
    partes: list[tuple[float, str]] = []
    for texto, size, oy, italico, x0, _fonte in item.spans:
        t = html.escape(texto.replace(" ", " "))
        if not texto.strip():
            partes.append((x0, t))
            continue
        pequeno = size < 0.85 * base
        if pequeno and oy < baseline - 0.15 * base:
            t = f"<sup>{t}</sup>"
        elif pequeno and oy > baseline + 0.1 * base:
            t = f"<sub>{t}</sub>"
        elif italico:
            t = f"<i>{t}</i>"
        partes.append((x0, t))
    for x0, nome in item.inline_imgs:
        partes.append((x0, f'<img class="formula" src="figuras/{nome}" alt="fórmula">'))
    partes.sort(key=lambda p: p[0])
    out = "".join(p[1] for p in partes)
    return re.sub(r"</sup><sup>|</sub><sub>|</i><i>", "", out)


def _vector_figures(page, rect, banda: tuple[float, float] | None = None) -> list[tuple[float, float, float, float]]:
    """Agrupa desenhos vetoriais (gráficos, malhas, esquemas) em retângulos de figura dentro do recorte."""
    import pymupdf

    caixas: list[pymupdf.Rect] = []
    for d in page.get_drawings():
        r = d["rect"]
        if not r.intersects(rect):
            continue
        if len(d["items"]) > 150 or (r.height < 12 and r.width > 120):
            continue                      # marca d'água do cabeçalho (texto vetorial) e réguas
        fundo = d.get("fill")
        if d.get("color") is None and fundo is not None and all(c > 0.97 for c in fundo):
            continue                      # retângulo branco de fundo: não tem tinta
        if banda is not None and banda[0] <= (r.y0 + r.y1) / 2 <= banda[1]:
            continue                      # enfeite ao lado do título "QUESTÃO N"
        if r.width > 0.97 * rect.width and r.height < 4:
            continue                      # filete que cruza a coluna toda
        caixas.append(pymupdf.Rect(r) + (-3, -3, 3, 3))
    grupos: list[pymupdf.Rect] = []
    for c in caixas:
        c = pymupdf.Rect(c)
        mudou = True
        while mudou:
            mudou = False
            for g in list(grupos):
                if g.intersects(c):
                    c |= g
                    grupos.remove(g)
                    mudou = True
        grupos.append(c)
    return [(g.x0 + 3, g.y0 + 3, g.x1 - 3, g.y1 - 3) for g in grupos
            if (g.width - 6) >= FIG_MIN_W and (g.height - 6) >= FIG_MIN_H]


def _barras(page, rect) -> list[tuple[float, float, float, float]]:
    """Traços horizontais finos (barras de fração, vinculo de raiz) dentro do recorte."""
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.height < 2.2 and 8 < r.width < 0.8 * rect.width and r.intersects(rect) and len(d["items"]) <= 12:
            out.append((r.x0, r.y0, r.x1, r.y1))
    return out


def _unir(a: tuple, b: tuple) -> tuple:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _cruza(a: tuple, b: tuple, folga: float = 0.0) -> bool:
    return a[0] - folga < b[2] and b[0] - folga < a[2] and a[1] - folga < b[3] and b[1] - folga < a[3]


def _figuras_em_pagina_raster(page, rect, linhas: list, banda) -> list[tuple[float, float, float, float]]:
    """Cadernos de 2024 e 2025: a questão inteira é uma imagem, com o texto numa camada invisível por cima.

    Tudo o que tem tinta e NÃO está sob uma linha de texto é figura ou tabela. Acha essas regiões olhando a imagem."""
    import numpy as np
    import pymupdf

    z = 1.5
    pix = page.get_pixmap(clip=rect, matrix=pymupdf.Matrix(z, z), alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    tinta = arr.min(axis=2) < 235
    h, w = tinta.shape
    for l in linhas:                                     # o que é texto não conta
        x0, x1 = int(max(0, (l.x0 - rect.x0 - 2) * z)), int(min(w, (l.x1 - rect.x0 + 2) * z))
        y0, y1 = int(max(0, (l.y0 - rect.y0 - 1.5) * z)), int(min(h, (l.y1 - rect.y0 + 1.5) * z))
        tinta[y0:y1, x0:x1] = False
    if banda is not None:                                # título "QUESTÃO N" e seu enfeite
        tinta[int(max(0, (banda[0] - rect.y0) * z)):int(min(h, (banda[1] - rect.y0) * z)), :] = False
    bs = 10                                              # grade de blocos de 10 px: junta a tinta próxima
    gh, gw = h // bs, w // bs
    if gh == 0 or gw == 0:
        return []
    grade = tinta[:gh * bs, :gw * bs].reshape(gh, bs, gw, bs).sum(axis=(1, 3)) >= 6
    visto = np.zeros_like(grade, dtype=bool)
    saidas = []
    for i in range(gh):
        for j in range(gw):
            if not grade[i, j] or visto[i, j]:
                continue
            pilha, comp = [(i, j)], []
            visto[i, j] = True
            while pilha:
                a, b = pilha.pop()
                comp.append((a, b))
                for da in (-1, 0, 1):
                    for db in (-1, 0, 1):
                        na, nb = a + da, b + db
                        if 0 <= na < gh and 0 <= nb < gw and grade[na, nb] and not visto[na, nb]:
                            visto[na, nb] = True
                            pilha.append((na, nb))
            ya, yb = min(c[0] for c in comp), max(c[0] for c in comp) + 1
            xa, xb = min(c[1] for c in comp), max(c[1] for c in comp) + 1
            wpt, hpt = (xb - xa) * bs / z, (yb - ya) * bs / z
            if wpt >= FIG_MIN_W and hpt >= FIG_MIN_H and len(comp) >= 12:
                saidas.append((rect.x0 + xa * bs / z, rect.y0 + ya * bs / z, rect.x0 + xb * bs / z, rect.y0 + yb * bs / z))
    return saidas


def _tabelas(linhas: list) -> list[tuple[float, float, float, float]]:
    """Tabelas pelo texto: linhas curtas alinhadas em colunas, em duas ou mais fileiras seguidas."""
    celulas = [l for l in linhas if not l.marcador and not l.vertical and len(_plain(l).strip()) <= 22]
    fileiras: dict[int, list] = {}
    for l in celulas:
        fileiras.setdefault(round(((l.y0 + l.y1) / 2) / 3.0), []).append(l)
    boas = []
    for k, ls in sorted(fileiras.items()):
        ls.sort(key=lambda l: l.x0)
        separadas = all(b.x0 - a.x1 > 6 for a, b in zip(ls, ls[1:]))
        if len(ls) >= 2 and separadas and (ls[-1].x1 - ls[0].x0) > 90:
            boas.append((k, ls))
    tabelas: list[list] = []
    for k, ls in boas:
        if tabelas and k - tabelas[-1][-1][0] <= 16 and len(ls) == len(tabelas[-1][-1][1]):
            tabelas[-1].append((k, ls))
        else:
            tabelas.append([(k, ls)])
    out = []
    for t in tabelas:
        colunas = len(t[0][1])
        if (colunas >= 3 and len(t) >= 2) or (colunas == 2 and len(t) >= 3):
            todas = [l for _, ls in t for l in ls]
            out.append((min(l.x0 for l in todas) - 8, min(l.y0 for l in todas) - 5, max(l.x1 for l in todas) + 8, max(l.y1 for l in todas) + 5))
    return out


def _collect_items(doc, parts, fig_dir: Path, prefix: str, zoom: float) -> list[Item]:
    import pymupdf

    fig_dir.mkdir(parents=True, exist_ok=True)
    ordered: list[Item] = []
    n_fig = 0
    cortados: set[str] = set()      # recortes de fórmula com tinta encostada na borda de cima ou de baixo (provável corte)

    def salvar(page, rect, box, folga=2.0, formula=False) -> str:
        nonlocal n_fig
        n_fig += 1
        nome = f"{prefix}_f{n_fig}.png"
        clip = (pymupdf.Rect(*box) + (-folga, -folga, folga, folga)) & rect
        if clip.is_empty or clip.width < 2 or clip.height < 2:
            return None
        pix = page.get_pixmap(clip=clip, matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        pix.save(str(fig_dir / nome))
        if formula:
            import numpy as np
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
            if (arr[0].min(axis=1) < 150).any() or (arr[-1].min(axis=1) < 150).any():
                cortados.add(nome)
        return nome

    for pno, rect in parts:
        page = doc[pno]
        d = page.get_text("dict", clip=rect)

        # 1) linhas de texto
        linhas: list[Item] = []
        for b in d["blocks"]:
            if b["type"] != 0:
                continue
            for ln in b["lines"]:
                spans = [(s["text"], s["size"], s["origin"][1], bool(s["flags"] & 2), s["bbox"][0], s["font"])
                         for s in ln["spans"] if s["text"] != ""]
                texto = "".join(s[0] for s in spans).strip()
                if not texto or re.fullmatch(r"(?i)quest[õo]es de \d+ a \d+", texto):
                    continue    # cabeçalho de página ("Questões de 136 a 180") não é da questão
                x0, y0, x1, y1 = ln["bbox"]
                it = Item("linha", y0, y1, x0, x1, spans=spans, page=pno)
                it.vertical = abs(ln.get("dir", (1, 0))[0]) < 0.5
                if _MARKER_FONT in spans[0][5] and spans[0][0].strip() in tuple("ABCDE"):
                    it.marcador = spans[0][0].strip()
                linhas.append(it)

        # 2) figuras: imagens do PDF (grandes ou pequenas) e desenhos vetoriais
        caixas: list[tuple] = []          # figuras grandes (imagem ou vetor)
        pequenas: list[tuple[tuple, str]] = []
        for b in d["blocks"]:
            if b["type"] != 1:
                continue
            x0, y0, x1, y1 = b["bbox"]
            w, h = x1 - x0, y1 - y0
            if w <= 1 or h <= 1:
                continue
            if h <= INLINE_IMG_MAX_H and w <= INLINE_IMG_MAX_W:
                nome_p = salvar(page, rect, (x0, y0, x1, y1))
                if nome_p:
                    pequenas.append(((x0, y0, x1, y1), nome_p))
            else:
                caixas.append((x0, y0, x1, y1))
        pre_formulas: list[tuple] = []
        titulo = [l for l in linhas if _HEADING_LINE.fullmatch(_plain(l))]
        banda = (min(l.y0 for l in titulo) - 4, max(l.y1 for l in titulo) + 4) if titulo else None
        for v in _vector_figures(page, rect, banda):
            if any(min(c[2], v[2]) - max(c[0], v[0]) > 0.6 * (v[2] - v[0]) and min(c[3], v[3]) - max(c[1], v[1]) > 0.6 * (v[3] - v[1]) for c in caixas):
                continue
            if (v[3] - v[1]) < 60 and (v[2] - v[0]) < 260:
                pre_formulas.append(v)      # equação desenhada: entra como fórmula, sem absorver o parágrafo vizinho
            else:
                caixas.append(v)

        # 2b) figuras lado a lado na mesma faixa viram uma só; rótulos e legendas curtos coladinhos entram na figura
        def juntar(cs: list[tuple]) -> list[tuple]:
            mudou = True
            while mudou:
                mudou = False
                for i in range(len(cs)):
                    for j in range(i + 1, len(cs)):
                        a, b = cs[i], cs[j]
                        sobre_v = min(a[3], b[3]) - max(a[1], b[1])
                        sobre_h = min(a[2], b[2]) - max(a[0], b[0])
                        empilhadas = sobre_h >= 0.7 * min(a[2] - a[0], b[2] - b[0]) and sobre_v >= -8.0   # ex.: cabeçalho e corpo de uma tabela
                        if (sobre_v > 0.5 * min(a[3] - a[1], b[3] - b[1]) and _cruza(a, b, 40.0)) or empilhadas:
                            cs[i] = _unir(a, b)
                            del cs[j]
                            mudou = True
                            break
                    if mudou:
                        break
            return cs

        area_rect = max(rect.get_area(), 1.0)
        raster = [c for c in caixas if ((pymupdf.Rect(*c) & rect).get_area() / area_rect) >= 0.8]
        if raster:       # página rasterizada (2024 e 2025): a imagem grande não é figura; o que sobra sem texto é
            caixas = [c for c in caixas if c not in raster]
            caixas.extend(_figuras_em_pagina_raster(page, rect, linhas, banda))
        caixas.extend(_tabelas(linhas))
        caixas = juntar(caixas)
        for _ in range(3):
            for k, c in enumerate(caixas):
                for l in linhas:
                    t = _plain(l).strip()
                    if l.marcador or len(t) > 40:
                        continue
                    # dentro da figura: título de eixo, rótulo; colado nela: só rótulos bem curtos ("8 cm", "?");
                    # a última linha de um parágrafo ao lado do desenho ("respectivamente.") fica fora
                    cx, cy = (l.x0 + l.x1) / 2, (l.y0 + l.y1) / 2
                    dentro = c[0] - 4 <= cx <= c[2] + 4 and c[1] - 4 <= cy <= c[3] + 4
                    folga = 0.0
                    if dentro:
                        folga = 4.0
                    elif len(t) <= 8:
                        folga = 9.0
                    if _LEGENDA.match(t):
                        folga = max(folga, 18.0)            # "Figura 1" costuma ficar um pouco abaixo do desenho
                    elif _ROTULO_NUMERICO.match(t) and len(t) <= 24:
                        folga = max(folga, 22.0)            # números de eixo ficam mais afastados
                    elif l.vertical:
                        folga = max(folga, 22.0)            # título do eixo y (texto girado)
                    elif (c[3] - c[1]) >= 60 and abs(cx - (c[0] + c[2]) / 2) <= 0.25 * (c[2] - c[0]) + 10 and l.x0 > rect.x0 + 25:
                        folga = max(folga, 16.0)            # título do eixo x: centrado sob o gráfico (o fim de um parágrafo não é)
                    if folga and _cruza(c, (l.x0, l.y0, l.x1, l.y1), folga):
                        caixas[k] = c = _unir(c, (l.x0, l.y0, l.x1, l.y1))
            caixas = juntar(caixas)
        absorvidas = {id(l) for l in linhas if not l.marcador and any(
            c[0] - 1 <= (l.x0 + l.x1) / 2 <= c[2] + 1 and c[1] - 1 <= (l.y0 + l.y1) / 2 <= c[3] + 1 for c in caixas)}

        # 2c) alternativas em lista vertical (A a E uma sob a outra): se a faixa de uma alternativa tem matemática
        #     (barra de fração, glifo desenhado, linhas empilhadas, texto ilegível), a faixa inteira vira UMA imagem,
        #     alinhada com a letra. Evita que fórmulas de alternativas vizinhas se misturem.
        formulas: list[tuple] = []
        faixas_matematicas: list[tuple] = []
        marc_linhas = sorted((l for l in linhas if l.marcador and id(l) not in absorvidas), key=lambda l: l.y0)
        unicos: list[Item] = []
        for m in marc_linhas:
            if unicos and unicos[-1].marcador == m.marcador and abs(unicos[-1].spans[0][2] - m.spans[0][2]) < 6:
                continue
            unicos.append(m)
        seq = None
        for k in range(len(unicos) - 4):
            cand = unicos[k:k + 5]
            if [c.marcador for c in cand] == list("ABCDE") and max(c.x0 for c in cand) - min(c.x0 for c in cand) <= 4                and all(b.spans[0][2] - a.spans[0][2] > 8 for a, b in zip(cand, cand[1:])):
                seq = cand
        if seq:
            # a "linha" do marcador pode ser altíssima (a letra e a equação inteira): o centro vem da letra (linha de base)
            centros = [m.spans[0][2] - 3.5 for m in seq]
            barras_p = _barras(page, rect)
            glifos_p = []
            for d_ in page.get_drawings():
                g = d_["rect"]
                if g.intersects(rect) and g.width <= 18 and g.height <= 18 and len(d_["items"]) >= 4:
                    glifos_p.append((g.x0, g.y0, g.x1, g.y1))
            for k, m in enumerate(seq):
                topo = (centros[k - 1] + centros[k]) / 2 if k > 0 else centros[k] - (centros[1] - centros[0]) / 2
                if k == 0:     # não invade as linhas longas do enunciado
                    acima = [l.y1 for l in linhas if not l.marcador and len(_plain(l).strip()) > 20 and l.y1 <= centros[0] + 2]
                    if acima:
                        topo = max(topo, max(acima))
                base = (centros[k] + centros[k + 1]) / 2 if k < 4 else centros[k] + (centros[k] - centros[k - 1]) / 2
                dentro_f = lambda b, t=topo, bs=base, mm=m: t <= (b[1] + b[3]) / 2 <= bs and b[0] >= mm.x0 + 10   # noqa: E731  (10 pt = largura da letra em círculo)
                ls = [l for l in linhas if not l.marcador and id(l) not in absorvidas and dentro_f((l.x0, l.y0, l.x1, l.y1))]
                resto = [sp for sp in m.spans[1:] if sp[0].strip()]
                bars = [b for b in barras_p if dentro_f(b)]
                gls = [g for g in glifos_p if dentro_f(g)]
                suspeito = any(_SUSPEITO.search(_plain(l)) for l in ls) or any(_SUSPEITO.search(sp[0]) for sp in resto)
                empilhadas = any(0 <= b2.y0 - a2.y1 <= 5 and min(a2.x1, b2.x1) - max(a2.x0, b2.x0) >= 0.5 * min(a2.x1 - a2.x0, b2.x1 - b2.x0)
                                 and len(_plain(a2).strip()) <= 14 and len(_plain(b2).strip()) <= 14 for a2 in ls for b2 in ls if a2 is not b2)
                if not (bars or gls or suspeito or empilhadas):
                    continue
                caixa_b = None
                for it in [(l.x0, l.y0, l.x1, l.y1) for l in ls] + bars + gls:
                    caixa_b = it if caixa_b is None else _unir(caixa_b, it)
                if resto:
                    r0 = (resto[0][4], m.y0, m.x1, m.y1)
                    caixa_b = r0 if caixa_b is None else _unir(caixa_b, r0)
                if caixa_b is None:
                    continue
                faixas_matematicas.append((topo, base, m.x0 + 10))
                formulas.append(caixa_b)
                for l in ls:
                    absorvidas.add(id(l))
                m.spans = m.spans[:1]       # a linha do marcador fica só com a letra; o resto está na imagem

        def em_faixa(b: tuple) -> bool:
            return any(t <= (b[1] + b[3]) / 2 <= b2 and b[0] >= x0m for t, b2, x0m in faixas_matematicas)

        # 3) frações: barra fina com linhas em cima e embaixo; as vizinhas curtas da mesma linha entram ("Y =", "− X")
        formulas = formulas + [f for f in pre_formulas if not any(t <= (f[1] + f[3]) / 2 <= b2 and f[0] >= x0m for t, b2, x0m in faixas_matematicas)
                               and not any(_cruza(f, c) for c in caixas)]   # desenho pequeno dentro de uma tabela ou figura já recortada não é fórmula
        # glifos desenhados em vetor (parênteses, pontos, sinais) no meio de uma linha: a linha vira imagem
        for d_ in page.get_drawings():
            g = d_["rect"]
            if not g.intersects(rect) or g.width > 18 or g.height > 18 or len(d_["items"]) < 4:
                continue
            gb = (g.x0, g.y0, g.x1, g.y1)
            if em_faixa(gb):
                continue
            if any(c[0] <= gb[0] and gb[2] <= c[2] and c[1] <= gb[1] and gb[3] <= c[3] for c in caixas):
                continue
            if any(l for l in linhas if id(l) not in absorvidas and not l.marcador and len(_plain(l).strip()) <= 40
                   and (l.x0 - 2 <= (g.x0 + g.x1) / 2 <= l.x1 + 2) and min(l.y1, g.y1) - max(l.y0, g.y0) > 0.5 * g.height):
                formulas.append(gb)
        # linhas curtas uma sobre a outra (fração escrita com sublinhado, expoente alto): equação empilhada
        curtas = [l for l in linhas if id(l) not in absorvidas and not l.marcador and not l.vertical and len(_plain(l).strip()) <= 14
                  and not em_faixa((l.x0, l.y0, l.x1, l.y1))]
        for a in curtas:
            for b in curtas:
                if b is a or not (0 <= b.y0 - a.y1 <= 5):
                    continue
                sobre = min(a.x1, b.x1) - max(a.x0, b.x0)
                if sobre >= 0.5 * min(a.x1 - a.x0, b.x1 - b.x0):
                    formulas.append(_unir((a.x0, a.y0, a.x1, a.y1), (b.x0, b.y0, b.x1, b.y1)))
        # linhas com texto ilegível (fonte com mapeamento quebrado) viram imagem: melhor a foto fiel do que lixo
        for l in linhas:
            if id(l) not in absorvidas and _SUSPEITO.search(_plain(l)) and not em_faixa((l.x0, l.y0, l.x1, l.y1)):
                formulas.append((l.x0, l.y0, l.x1, l.y1))
        for bx0, by0, bx1, by1 in _barras(page, rect):
            if em_faixa((bx0, by0, bx1, by1)):
                continue    # já resolvido junto com a alternativa
            if any(c[0] <= bx0 and bx1 <= c[2] and c[1] <= by0 and by1 <= c[3] for c in caixas):
                continue    # fio de gráfico ou de tabela
            def termo(l: Item) -> bool:
                return (id(l) not in absorvidas and not l.marcador and len(_plain(l).strip()) <= 18
                        and (l.x1 - l.x0) <= (bx1 - bx0) + 14 and bx0 - 6 <= (l.x0 + l.x1) / 2 <= bx1 + 6)
            acima = [l for l in linhas if termo(l) and by0 - 18 <= l.y1 <= by0 + 3]
            abaixo = [l for l in linhas if termo(l) and by1 - 3 <= l.y0 <= by1 + 18]
            if acima and abaixo:
                g = (bx0, by0, bx1, by1)
                for l in acima + abaixo:
                    g = _unir(g, (l.x0, l.y0, l.x1, l.y1))
                formulas.append(g)
        marcadas = [l for l in linhas if l.marcador]

        def marcas_em(u: tuple) -> int:
            return sum(1 for m in marcadas if u[1] - 1 <= (m.y0 + m.y1) / 2 <= u[3] + 1)

        i = 0
        while i < len(formulas):          # frações aninhadas ou coladas viram uma fórmula só (nunca entre duas alternativas)
            j = i + 1
            while j < len(formulas):
                if _cruza(formulas[i], formulas[j], 3.0) and marcas_em(_unir(formulas[i], formulas[j])) <= 1:
                    formulas[i] = _unir(formulas[i], formulas[j])
                    del formulas[j]
                    j = i + 1
                else:
                    j += 1
            i += 1
        for k, g in enumerate(formulas):
            for _ in range(3):
                for l in linhas:
                    if id(l) in absorvidas or l.marcador and False:
                        continue
                    cy = (l.y0 + l.y1) / 2
                    if g[1] - 2 <= cy <= g[3] + 2 and len(_plain(l).strip()) <= 14 and _cruza(g, (l.x0, l.y0, l.x1, l.y1), 14.0):
                        if l.marcador:
                            # a linha começa com o marcador (letra em círculo): só o texto depois dele entra na fórmula
                            resto = l.spans[1:]
                            if resto:
                                x_ini = resto[0][4]
                                g = _unir(g, (x_ini, l.y0, l.x1, l.y1))
                        else:
                            g = _unir(g, (l.x0, l.y0, l.x1, l.y1))
            formulas[k] = g
        for g in formulas:
            for l in linhas:
                if id(l) in absorvidas:
                    continue
                cx, cy = (l.x0 + l.x1) / 2, (l.y0 + l.y1) / 2
                if l.marcador:
                    resto = l.spans[1:]
                    if resto and g[1] - 2 <= cy <= g[3] + 2 and resto[0][4] >= g[0] - 1 and l.x1 <= g[2] + 1:
                        l.spans = l.spans[:1]          # fica só a letra; o resto está na imagem da fórmula
                elif g[0] - 1 <= cx <= g[2] + 1 and g[1] - 1 <= cy <= g[3] + 1:
                    absorvidas.add(id(l))

        # 4) recorta e monta os itens
        figs: list[Item] = []
        for (x0, y0, x1, y1) in caixas:
            nome = salvar(page, rect, (x0, y0, x1, y1), 1.0)
            if nome:
                figs.append(Item("figura", y0, y1, x0, x1, page=pno, file=nome))
        for (x0, y0, x1, y1) in formulas:
            nome = salvar(page, rect, (x0, y0, x1, y1), 1.0, formula=True)
            if nome:
                figs.append(Item("figura", y0, y1, x0, x1, page=pno, file=nome))
                figs[-1].formula = True
                figs[-1].corte = nome in cortados
        linhas = [l for l in linhas if id(l) not in absorvidas]
        for (x0, y0, x1, y1), nome in pequenas:
            alvo = max(linhas, key=lambda L: min(L.y1, y1) - max(L.y0, y0), default=None)
            if alvo is not None and min(alvo.y1, y1) - max(alvo.y0, y0) > 0.4 * (y1 - y0):
                alvo.inline_imgs.append((x0, nome))
                alvo.x0, alvo.x1 = min(alvo.x0, x0), max(alvo.x1, x1)
            else:
                figs.append(Item("figura", y0, y1, x0, x1, page=pno, file=nome))
        for l in linhas:
            normais = [s[2] for s in l.spans if s[1] >= 0.85 * 10 and s[0].strip()] or [s[2] for s in l.spans]
            l.chave = statistics.median(normais) - 8.0     # linha de base: a letra grande do marcador não desloca a ordem
        for f in figs:
            f.chave = (f.y0 + f.y1) / 2 + 2.0 if f.formula else f.y0    # logo depois da letra da alternativa que está no meio da equação
        chunk = linhas + figs
        chunk.sort(key=lambda it: (round(it.chave, 0), it.x0))
        ordered.extend(chunk)
    return ordered


def _faixas_texto(items: list[Item]) -> tuple[int, dict[str, tuple[int, int]]] | None:
    """Alternativas em texto: faixas de linhas, de cada marcador até o próximo."""
    marcas = [(it.marcador, i, it.x0) for i, it in enumerate(items) if it.marcador]
    if not marcas:   # sem a fonte do marcador (outro caderno): letra no começo da linha, alinhada
        for i, it in enumerate(items):
            m = it.kind == "linha" and re.match(r"^([A-E])(?:[ \t ]+|$)", _plain(it))
            if m:
                marcas.append((m.group(1), i, it.x0))
    dedup: list[tuple[str, int, float]] = []
    for letra, i, x in marcas:
        if dedup and dedup[-1][0] == letra and i - dedup[-1][1] <= 2:
            continue   # marcador repetido (visto em 2022 e 2023): a faixa cobre as duas linhas
        dedup.append((letra, i, x))
    start = None
    for k in range(len(dedup)):
        seq = dedup[k:k + 5]
        if [c[0] for c in seq] == list("ABCDE") and max(c[2] for c in seq) - min(c[2] for c in seq) <= 4.0:
            start = k
    if start is None:
        return None
    esc = dedup[start:start + 5]
    faixas = {}
    for n, (letra, i, _x) in enumerate(esc):
        faixas[letra] = (i, esc[n + 1][1] if n + 1 < len(esc) else len(items))
    return esc[0][1], faixas


def _alternativas_em_figuras(items: list[Item]) -> tuple[list[Item], tuple] | None:
    """Alternativas que são gráficos: a partir do primeiro marcador só há figuras (e as letras), nenhuma linha de texto.

    Devolve (itens do enunciado, (página, caixa que cobre as 5 alternativas com as letras)). A tela mostra essa região
    como uma imagem só: fiel ao original, e evita separar rótulos de eixo que ficam entre um gráfico e outro."""
    marcadores = [it for it in items if it.marcador]
    if len({m.marcador for m in marcadores}) < 5:
        return None
    primeiro = min(marcadores, key=lambda m: (m.page, m.y0))
    pagina, topo = primeiro.page, primeiro.y0
    regiao = [it for it in items if it.page == pagina and it.y1 >= topo - 30 and not it.marcador]
    figs = [it for it in regiao if it.kind == "figura"]
    textos = [it for it in regiao if it.kind == "linha"]
    # sobram, no máximo, títulos de eixo curtos ("Quantidade de itens produzidos") ao lado dos gráficos
    if not figs or len(textos) > 12 or any(len(_plain(t).strip()) > 24 for t in textos) or sum(1 for m in marcadores if m.page == pagina) < 5:
        return None
    caixa = (min(f.x0 for f in figs), min(f.y0 for f in figs), max(f.x1 for f in figs), max(f.y1 for f in figs))
    for t in textos:
        caixa = (min(caixa[0], t.x0), min(caixa[1], t.y0), max(caixa[2], t.x1), max(caixa[3], t.y1))
    for m in marcadores:
        caixa = (min(caixa[0], m.x0), min(caixa[1], m.y0), max(caixa[2], m.x1), max(caixa[3], m.y1))
    caixa = (caixa[0] - 4, caixa[1] - 10, caixa[2] + 8, caixa[3] + 10)
    enunciado = [it for it in items if not it.marcador and not (it.page == pagina and it.y0 >= caixa[1] - 1)]
    return enunciado, (pagina, caixa)


def _paragraphs(items: list[Item], base: float) -> list[dict]:
    """Linhas -> blocos (parágrafos de texto e figuras), na ordem de leitura."""
    blocos: list[dict] = []
    atual: list[str] = []
    ultimo: Item | None = None

    def fechar():
        nonlocal atual
        if atual:
            # o PDF separa a ligadura do resto da palavra ("fi xadas", "gráfi co"): junta de volta
            blocos.append({"tipo": "texto", "html": _LIGADURA.sub(lambda m: m.group(1) or m.group(2), " ".join(atual)).strip()})
            atual = []

    for it in items:
        if it.kind == "figura":
            fechar()
            blocos.append({"tipo": "figura", "arquivo": it.file, "formula": it.formula, "largura_pt": round(it.x1 - it.x0, 1)})
            ultimo = None
            continue
        if _HEADING_LINE.fullmatch(_plain(it)):
            continue
        h = _line_html(it, base)
        if not h.strip():
            continue
        if ultimo is not None:
            altura = max(ultimo.y1 - ultimo.y0, 1.0)
            if it.y0 - ultimo.y1 > 0.55 * altura or it.x0 - ultimo.x0 > 30:   # respiro maior ou linha recuada = novo parágrafo
                fechar()
        atual.append(h)
        ultimo = it
    fechar()
    return blocos


def _sem_marcador(trecho: list[Item]) -> list[Item]:
    """Tira a letra do marcador (e a linha que só repete o marcador) do começo da alternativa."""
    out: list[Item] = []
    for it in trecho:
        if it.kind == "linha" and (it.marcador or re.fullmatch(r"[A-E][ \t ]*", _plain(it))):
            resto = list(it.spans)
            if resto and re.fullmatch(r"[A-E][ \t ]*", resto[0][0]):
                resto = resto[1:]
            elif resto:
                resto[0] = (re.sub(r"^[A-E][ \t ]*", "", resto[0][0], count=1), *resto[0][1:])
            if not "".join(s[0] for s in resto).strip() and not it.inline_imgs:
                continue
            it = Item(it.kind, it.y0, it.y1, it.x0, it.x1, spans=resto, page=it.page, inline_imgs=it.inline_imgs)
        out.append(it)
    return out


def extrair_questao(doc, parts, fig_dir: str | Path, prefix: str, zoom: float = 2.5) -> dict:
    """Questão como estrutura: {"enunciado": [blocos], "alternativas": {A: [blocos]}, "alternativas_ok": bool, "modo": str}."""
    items = _collect_items(doc, parts, Path(fig_dir), prefix, zoom)
    base = _base_size(items)

    em_fig = _alternativas_em_figuras(items)
    if em_fig is not None:
        import pymupdf
        enun, (pno, caixa) = em_fig
        alvo = pymupdf.Rect(*caixa)
        # a questão pode ter dois recortes na mesma página (duas colunas): vale o que mais cobre a região
        rect = max((r for p, r in parts if p == pno), key=lambda r: (r & alvo).get_area(), default=None)
        clip = (alvo & rect) if rect is not None else pymupdf.Rect()
        if clip.is_empty or clip.width < 2 or clip.height < 2:
            em_fig = None
    if em_fig is not None:
        nome = f"{prefix}_alternativas.png"
        doc[pno].get_pixmap(clip=clip, matrix=pymupdf.Matrix(zoom, zoom), alpha=False).save(str(Path(fig_dir) / nome))
        return {"enunciado": _paragraphs(enun, base), "alternativas": {}, "alternativas_ok": True, "modo": "figuras",
                "alternativas_imagem": {"arquivo": nome, "largura_pt": round(clip.width, 1)},
                "recorte_cortado": any(it.corte for it in items)}

    achado = _faixas_texto(items)
    if achado is None:
        return {"enunciado": _paragraphs(items, base), "alternativas": {}, "alternativas_ok": False, "modo": "sem_alternativas",
                "recorte_cortado": any(it.corte for it in items)}
    ini, faixas = achado
    enunciado = _paragraphs(items[:ini], base)
    alternativas = {letra: _paragraphs(_sem_marcador(items[a:b]), base) for letra, (a, b) in faixas.items()}
    ok = all(any(b["tipo"] == "figura" or b.get("html") for b in alternativas[l]) for l in "ABCDE")
    return {"enunciado": enunciado, "alternativas": alternativas, "alternativas_ok": ok, "modo": "texto",
            "recorte_cortado": any(it.corte for it in items)}
