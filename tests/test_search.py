"""Busca por palavras com fonte, e recusa quando não há base."""
import pytest

from tutor import db, search

SRC = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
       "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17", "file_hash": "d" * 64}


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    sid = db.add_source(c, SRC)
    h1 = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": "H1",
                          "descricao": "Reconhecer, no contexto social, diferentes significados e representações dos números racionais."}, sid)
    h2 = db.add_skill(c, {"area": "MT", "competencia": 2, "codigo": "H2",
                          "descricao": "Identificar padrões numéricos ou princípios de contagem."}, sid)
    db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 140, "gabarito": "A", "imagem_path": "i.png",
                    "enunciado": "Um comerciante aplica desconto de 20% sobre o preço de uma geladeira e calcula a porcentagem final.",
                    "alternativas": {x: "" for x in "ABCDE"}}, skill_id=h1, source_id=sid)
    db.add_explanation(c, texto="O desconto percentual é aplicado multiplicando o preço por (1 - taxa).",
                       origem="citada", source_id=sid, skill_id=h1)
    c.commit()
    return c


def test_tokens_drop_stopwords_accents_and_duplicates():
    assert search.tokens("O que é a Porcentagem de DESCONTO? desconto") == ["porcentagem", "desconto"]


def test_finds_skill_explanation_and_question_with_their_sources(conn):
    r = search.search(conn, "como calcular desconto percentual")
    kinds = {x["tipo"] for x in r["resultados"]}
    assert "explicacao" in kinds and r["mensagem"] is None
    for x in r["resultados"]:
        assert x["fonte"]["document"] == "Matriz (teste)" and x["fonte"]["license"] and x["trecho"]


def test_accent_insensitive_and_finds_the_skill_text(conn):
    r = search.search(conn, "numeros racionais")
    assert r["resultados"][0]["tipo"] == "habilidade" and r["resultados"][0]["titulo"] == "Habilidade MT-H1"


@pytest.mark.parametrize("q", ["quem ganhou a copa do mundo de 2014", "receita de bolo de cenoura",
                               "capital da França e sua população"])
def test_refuses_when_the_sources_do_not_cover_the_question(conn, q):
    r = search.search(conn, q)
    assert r["resultados"] == [] and "base" in r["mensagem"]


def test_a_single_matching_word_in_a_long_off_topic_question_is_not_enough(conn):
    assert search.search(conn, "qual é o preço do dólar hoje na bolsa de Tóquio")["resultados"] == []


def test_special_characters_cannot_break_the_query(conn):
    for q in ('desconto" OR 1=1 --', "NEAR(a b)", "*", "'", "desc*"):
        search.search(conn, q)           # não levanta exceção


def test_index_refreshes_when_content_changes(conn):
    assert search.search(conn, "combinatória arranjo")["resultados"] == []
    db.add_explanation(conn, texto="Arranjo e combinatória: contagem de agrupamentos ordenados.",
                       origem="autoral", source_id=1, skill_id=2)
    assert search.search(conn, "combinatória arranjo")["resultados"][0]["rotulo"] == "Texto autoral"


def test_generated_text_is_labelled_in_results(conn):
    db.add_explanation(conn, texto="Explicação gerada sobre geladeira e porcentagem de desconto final.", origem="gerada",
                       source_id=1, item_id=1, generated={"model": "m", "generated_at": "2026-12-18",
                                                          "snippets_used": ["x"], "reviewed": False})
    r = search.search(conn, "geladeira porcentagem desconto")
    assert any(x["rotulo"] == "Gerada por IA (não revisada)" for x in r["resultados"])
