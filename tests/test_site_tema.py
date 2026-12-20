"""Tema claro/escuro do site e do app: o botão existe em toda estrutura de página, o JavaScript carrega antes do desenho
(sem piscar), os dois temas têm contraste suficiente e nenhuma cor ficou "chumbada" fora dos tokens."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "site" / "public" / "assets" / "css"
LAYOUT = (ROOT / "site" / "app" / "layout.php").read_text(encoding="utf-8")


def _tokens():
    css = (CSS / "tokens.css").read_text(encoding="utf-8")

    def bloco(sel: str) -> dict[str, str]:
        i = css.index(sel)
        return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", css[i:css.index("}", i)]))

    claro = bloco(":root {")
    return claro, {**claro, **bloco('html[data-tema="escuro"]')}


def _lum(h: str) -> float:
    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _razao(a: str, b: str) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


# (texto, fundo): pares que existem de fato nas telas
PARES = [
    ("tinta-900", "papel-50"), ("tinta-900", "branco"), ("tinta-700", "papel-50"), ("tinta-700", "branco"),
    ("marca-600", "papel-50"), ("marca-600", "branco"), ("branco", "marca-600"), ("branco", "marca-700"),
    ("tinta-900", "destaque-400"), ("tinta-900", "destaque-300"), ("tinta-900", "marca-100"),
    ("sobre-escura", "superficie-escura"), ("area-escura-tx", "superficie-escura"), ("sobre-escura", "lateral-hover"),
    ("ok-tx", "ok-bg"), ("erro-tx", "erro-bg"), ("info-tx", "info-bg"), ("tinta-900", "erro-bg-suave"), ("tinta-900", "ok-bg-suave"),
    ("tinta-900", "hover-linha"), ("tinta-700", "fundo-fora"), ("erro-600", "papel-50"), ("erro-600", "branco"),
    ("sucesso-600", "papel-50"), ("aviso-700", "aviso-100"), ("tinta-900", "aviso-100"), ("branco", "erro-600"),
    ("branco", "erro-700"), ("tinta-fixa", "destaque-fixo"), ("sobre-escura", "fundo-video"),
]


def test_os_dois_temas_tem_contraste_de_texto_de_pelo_menos_4_5():
    for nome, tokens in zip(("claro", "escuro"), _tokens()):
        ruins = [(a, b, round(_razao(tokens[a], tokens[b]), 2)) for a, b in PARES if _razao(tokens[a], tokens[b]) < 4.5]
        assert not ruins, f"tema {nome}: {ruins}"
        for borda in ("borda-controle",):
            for fundo in ("papel-50", "branco"):
                assert _razao(tokens[borda], tokens[fundo]) >= 3, (nome, borda, fundo)


def test_tema_escuro_redefine_todos_os_papeis_de_cor_do_claro():
    claro, escuro = _tokens()
    css = (CSS / "tokens.css").read_text(encoding="utf-8")
    bloco_escuro = css[css.index('html[data-tema="escuro"]'):]
    fixos = {"fundo-video", "fundo-video-claro", "destaque-fixo", "tinta-fixa", "sobre-escura", "area-escura-tx", "lateral-hover"}
    faltando = [k for k in claro if k not in fixos and f"--{k}:" not in bloco_escuro and k not in ("sombra-1", "sombra-2")]
    assert not faltando, f"o tema escuro não redefine: {faltando}"


def test_css_nao_tem_cor_fixa_fora_dos_tokens():
    for nome in ("componentes.css", "app.css"):
        cores = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", (CSS / nome).read_text(encoding="utf-8"))
        assert not cores, f"{nome} tem cor fixa (use um token de tokens.css, senão o tema escuro quebra): {cores}"


def test_toda_estrutura_de_pagina_tem_o_botao_e_carrega_o_script_antes_do_desenho():
    assert LAYOUT.count("botao_tema()") >= 4          # definição + público + app + simples
    head = LAYOUT[LAYOUT.index("<head>"):LAYOUT.index("</head>")]
    linha_tema = next(l for l in head.splitlines() if "{$jsTema}" in l)
    linha_app = next(l for l in head.splitlines() if "{$js}" in l)
    assert "defer" not in linha_tema and "defer" in linha_app, "tema.js sem defer (aplica o tema antes do desenho); app.js com defer"
    assert head.index("{$jsTema}") > head.index("{$cssApp}") and head.index("{$jsTema}") < head.index("{$js}")
    assert "assets/js/tema.js" in LAYOUT


def test_script_do_tema_guarda_so_claro_ou_escuro_e_nao_usa_html_dinamico():
    for caminho in (ROOT / "site/public/assets/js/tema.js", ROOT / "src/tutor/web/static/tema.js"):
        js = caminho.read_text(encoding="utf-8")
        assert "innerHTML" not in js and "eval(" not in js
        assert "'claro' || v === 'escuro'" in js, "valor lido do armazenamento é validado"
        assert "prefers-color-scheme: dark" in js


def test_app_de_questoes_tem_o_botao_e_o_tema_manual():
    html = (ROOT / "src/tutor/web/static/index.html").read_text(encoding="utf-8")
    tokens = (ROOT / "src/tutor/web/static/tokens.css").read_text(encoding="utf-8")
    assert 'src="/static/tema.js"' in html and "data-tema-alternar" in html
    assert 'href="/static/tokens.css"' in html and 'html[data-tema="escuro"]' in tokens


def test_atalho_de_pular_o_video_nao_cobre_a_trilha_de_navegacao():
    """Regressão: o atalho local ficava 4rem acima do artigo, exatamente em cima da trilha (Biblioteca / Área / Assunto)."""
    css = (CSS / "app.css").read_text(encoding="utf-8")
    regra = re.search(r"\.pular--local \{([^}]*)\}", css).group(1)
    assert "clip-path" in regra and "inline-size: 1px" in regra, "fica recortado até receber o foco"
    assert "-4rem" not in regra
    assert ".pular--local:focus" in css


def test_trilha_nao_deixa_barra_solta_no_comeco_de_linha():
    css = (CSS / "app.css").read_text(encoding="utf-8")
    assert ".migalhas li:not(:last-child)::after" in css and ".migalhas li + li::before" not in css
