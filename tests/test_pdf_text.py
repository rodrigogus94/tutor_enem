"""Questão do Inep como texto estruturado (src/tutor/ingest/pdf_text.py).

Parte 1: funções puras, com itens sintéticos (rodam sempre).
Parte 2: PDFs reais em data/raw (pulam se a pasta não existir: os PDFs do Inep não vão para o Git, ver D26).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tutor.ingest import pdf_text as pt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def linha(texto, x0=31.0, y0=100.0, x1=None, marcador=None, size=10.0, fonte="ArialMT", altura=10.0):
    it = pt.Item("linha", y0, y0 + altura, x0, x1 if x1 is not None else x0 + 5 * len(texto),
                 spans=[(texto, size, y0 + 8, False, x0, fonte)])
    it.marcador = marcador
    return it


# ----------------------------------------------------------------------------- funções puras
@pytest.mark.parametrize("entrada,saida", [
    ("sobre a qual estão fi xadas três hastes", "sobre a qual estão fixadas três hastes"),
    ("o gráfi co mostra", "o gráfico mostra"),
    ("que fi ca centralizada", "que fica centralizada"),
    ("afl uentes", "afluentes"),
    ("o fim da fila", "o fim da fila"),        # palavras que já estão inteiras não mudam
    ("Figura 1", "Figura 1"),
])
def test_ligadura_separada_pelo_pdf_volta_a_palavra(entrada, saida):
    assert pt._LIGADURA.sub(lambda m: m.group(1) or m.group(2), entrada) == saida


@pytest.mark.parametrize("texto,suspeito", [
    ("Qual a quantidade máxima de camisetas", False),
    ("x ≤ 30 e y ≥ 5", False),
    ("30° graus, R$ 12,50 (50%)", False),
    ("°ê§§†Ü °†èê£?", True),     # texto embaralhado por fonte com mapeamento quebrado
    ("a\x1ab", True),                                                                  # código de controle no lugar de um símbolo
])
def test_texto_ilegivel_e_detectado(texto, suspeito):
    assert bool(pt._SUSPEITO.search(texto)) is suspeito


def test_legenda_e_rotulo_numerico():
    assert pt._LEGENDA.match("Figura 1") and pt._LEGENDA.match("Tabela 2") and not pt._LEGENDA.match("Figuras são")
    assert pt._ROTULO_NUMERICO.match("45 40 35") and not pt._ROTULO_NUMERICO.match("respectivamente.")


def test_alternativas_em_texto_sao_separadas_pelo_marcador():
    itens = [linha("O resultado é"), linha("A  12.", marcador="A", y0=120), linha("B  14.", marcador="B", y0=132),
             linha("C  16.", marcador="C", y0=144), linha("D  18.", marcador="D", y0=156), linha("E  20.", marcador="E", y0=168)]
    ini, faixas = pt._faixas_texto(itens)
    assert ini == 1 and list(faixas) == list("ABCDE") and faixas["A"] == (1, 2) and faixas["E"] == (5, 6)


def test_a_letra_A_de_um_artigo_no_enunciado_nao_vira_marcador():
    itens = [linha("A medida da altura é igual a"), linha("A  12.", marcador="A", y0=120), linha("B  14.", marcador="B", y0=132),
             linha("C  16.", marcador="C", y0=144), linha("D  18.", marcador="D", y0=156), linha("E  20.", marcador="E", y0=168)]
    ini, _ = pt._faixas_texto(itens)
    assert ini == 1


def test_marcador_repetido_em_duas_linhas_conta_uma_vez():
    """Cadernos de 2022 e 2023 trazem 'A' sozinho e depois 'A texto'."""
    itens = []
    y = 100.0
    for letra in "ABCDE":
        itens.append(linha(letra + "\t", marcador=letra, y0=y))
        itens.append(linha(letra + "\t 14,4.", marcador=letra, y0=y + 0.4))
        y += 14
    ini, faixas = pt._faixas_texto(itens)
    assert ini == 0 and len(faixas) == 5


def test_letras_soltas_dentro_de_formula_nao_formam_alternativas():
    """O A e o B de uma fração empilhada não estão na coluna dos marcadores."""
    itens = [linha("A", x0=80.0, marcador=None, y0=100), linha("B", x0=120.0, y0=110), linha("C", x0=60.0, y0=120)]
    assert pt._faixas_texto(itens) is None


def test_paragrafos_juntam_linhas_e_quebram_no_respiro():
    itens = [linha("Um clube deseja produzir", y0=100), linha("miniaturas em escala.", y0=111),
             linha("Outro paragrafo", y0=140)]
    blocos = pt._paragraphs(itens, 10.0)
    assert [b["tipo"] for b in blocos] == ["texto", "texto"]
    assert blocos[0]["html"] == "Um clube deseja produzir miniaturas em escala."


def test_expoente_e_indice_viram_sup_e_sub():
    it = pt.Item("linha", 100, 110, 31, 80, spans=[("x", 10.0, 108.0, False, 31.0, "ArialMT"),
                                                  ("2", 6.0, 104.0, False, 38.0, "ArialMT"),
                                                  (" + a", 10.0, 108.0, False, 42.0, "ArialMT"),
                                                  ("1", 6.0, 111.0, False, 52.0, "ArialMT")])
    assert pt._line_html(it, 10.0) == "x<sup>2</sup> + a<sub>1</sub>"


def test_texto_do_pdf_e_escapado_no_html():
    it = linha("<script>alert(1)</script> & 5 < 7")
    assert "<script>" not in pt._line_html(it, 10.0)
    assert "&lt;script&gt;" in pt._line_html(it, 10.0) and "&amp;" in pt._line_html(it, 10.0)


def test_tabela_e_reconhecida_por_celulas_alinhadas():
    celulas = []
    for k, y in enumerate((100.0, 120.0, 140.0)):
        for x in (31.0, 120.0, 200.0):
            celulas.append(linha(f"c{k}", x0=x, y0=y, x1=x + 30))
    caixas = pt._tabelas(celulas)
    assert len(caixas) == 1 and caixas[0][0] < 31 and caixas[0][2] > 230


def test_paragrafo_normal_nao_e_tabela():
    assert pt._tabelas([linha("uma linha de texto comum no enunciado", y0=100 + 12 * k) for k in range(5)]) == []


# ----------------------------------------------------------------------------- PDFs reais
pdfs = pytest.mark.skipif(not (RAW / "2020_PV_impresso_D2_CD5.pdf").exists(), reason="PDFs do Inep não estão em data/raw")


def _extrair(tmp_path, ano, numero):
    import pymupdf

    from tutor.ingest import pdf_inep

    doc = pymupdf.open(str(RAW / f"{ano}_PV_impresso_D2_CD5.pdf"))
    segs, _ = pdf_inep.question_segments(doc, 136, 180)
    return pt.extrair_questao(doc, segs[numero], tmp_path / "figuras", f"{ano}_{numero}")


def _texto(blocos):
    return " ".join(b["html"] for b in blocos if b["tipo"] == "texto")


@pdfs
def test_questao_com_figuras_vetoriais_e_alternativas_numericas(tmp_path):
    q = _extrair(tmp_path, 2020, 138)
    assert q["alternativas_ok"] and "fixadas" in _texto(q["enunciado"])        # ligadura reparada
    assert any(b["tipo"] == "figura" for b in q["enunciado"])
    assert [_texto(q["alternativas"][l]).strip() for l in "ABCDE"] == ["12.", "14.", "16.", "18.", "20."]
    assert "A medida da altura" in _texto(q["enunciado"])                      # o artigo "A" não virou marcador


@pdfs
def test_questao_so_texto_sai_limpa(tmp_path):
    q = _extrair(tmp_path, 2022, 160)
    assert q["modo"] == "texto" and not q["recorte_cortado"]
    assert [_texto(q["alternativas"][l]).strip() for l in "ABCDE"][0] == "1,80 e 0,60."
    assert not any(b["tipo"] == "figura" for b in q["enunciado"])


@pdfs
def test_alternativas_que_sao_fracoes_viram_uma_imagem_cada_com_a_sua_letra(tmp_path):
    q = _extrair(tmp_path, 2021, 139)
    assert q["alternativas_ok"] and not q["recorte_cortado"]
    for letra in "ABCDE":
        blocos = q["alternativas"][letra]
        assert len(blocos) == 1 and blocos[0]["tipo"] == "figura" and blocos[0]["formula"] is True


@pdfs
def test_alternativas_que_sao_graficos_viram_uma_imagem_so(tmp_path):
    q = _extrair(tmp_path, 2020, 136)
    assert q["modo"] == "figuras" and q["alternativas_ok"] and q["alternativas_imagem"]["arquivo"].endswith("_alternativas.png")
    assert (tmp_path / "figuras" / q["alternativas_imagem"]["arquivo"]).exists()


@pdfs
def test_texto_ilegivel_do_pdf_vira_imagem_em_vez_de_lixo(tmp_path):
    q = _extrair(tmp_path, 2021, 139)
    tudo = _texto(q["enunciado"])
    assert not pt._SUSPEITO.search(tudo), "nenhum caractere embaralhado pode ir para a tela"


@pdfs
def test_pagina_rasterizada_de_2025_mantem_a_tabela_colorida_como_figura(tmp_path):
    q = _extrair(tmp_path, 2025, 140)
    assert q["alternativas_ok"] and any(b["tipo"] == "figura" for b in q["enunciado"])
    assert "Na cantina de uma escola" in _texto(q["enunciado"])
    assert _texto(q["alternativas"]["A"]).strip() == "Batata chips."
