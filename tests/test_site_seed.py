"""Conteúdo do site de aulas: validação e semente (áreas, assuntos, vídeos, habilidades)."""
import copy
import datetime
import json
from pathlib import Path

import pytest

from tutor import db
from tutor.essay import load_criteria
from tutor.site_seed import AREAS, SiteContentError, build_seed, load_content, write_seed

ROOT = Path(__file__).resolve().parent.parent
SRC = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026, "license": "reprodução permitida citando a fonte",
       "accessed_at": "2026-12-18", "file_hash": "e" * 64}
TITLES = {1: "Competência um", 2: "Competência dois", 3: "Competência três", 4: "Competência quatro", 5: "Competência cinco"}


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    sid = db.add_source(c, SRC)
    for k in (1, 2, 3):
        db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": f"H{k}", "descricao": f"Habilidade {k}"}, sid)
    c.commit()
    return c


def vid(n: int) -> str:
    return f"abcdefghi{n:02d}"


def aula(n, **kw):
    return {"titulo": f"Aula {n}", "youtube": vid(n), "canal": "Canal", "titulo_video": f"Título {n}", **kw}


def content():
    def area(slug, assuntos):
        return {"slug": slug, "assuntos": assuntos}
    return {"verificado_em": "2026-12-18", "areas": [
        area("linguagens", [{"slug": "interpretacao", "nome": "Interpretação", "descricao": "Texto e sentido do texto.", "aulas": [aula(1)]}]),
        area("matematica", [
            {"slug": "porcentagem", "nome": "Porcentagem", "descricao": "Aumentos e descontos.", "habilidades": ["H3"], "aulas": [aula(2), aula(3)]},
            {"slug": "funcoes", "nome": "Funções", "descricao": "Função afim e quadrática.", "habilidades": ["H1", "H2"], "aulas": [aula(4)]}]),
        area("natureza", [{"slug": "cinematica", "nome": "Cinemática", "descricao": "Movimento e velocidade.", "aulas": [aula(5)]}]),
        area("humanas", [{"slug": "republica", "nome": "Primeira República", "descricao": "República Velha no Brasil.", "aulas": [aula(6)]}]),
        area("redacao", [{"slug": "proposta", "nome": "Proposta", "descricao": "Proposta de intervenção.", "competencias_redacao": [5], "aulas": [aula(7)]}]),
    ]}


def errors_of(conn, mutate):
    c = copy.deepcopy(content()); mutate(c)
    with pytest.raises(SiteContentError) as e:
        build_seed(conn, c, TITLES)
    return " | ".join(e.value.errors)


def test_valid_content_becomes_a_seed_with_orders_and_links(conn):
    seed = build_seed(conn, content(), TITLES, today=datetime.date(2026, 12, 18))
    assert [a["slug"] for a in seed["areas"]] == [s for s, _, _ in AREAS] and seed["gerado_em"] == "2026-12-18"
    by = {(x["area"], x["slug"]): x for x in seed["assuntos"]}
    assert by[("matematica", "porcentagem")]["habilidades"] == ["H3"] and by[("matematica", "funcoes")]["ordem"] == 2
    assert by[("redacao", "proposta")]["competencias_redacao"] == [{"numero": 5, "titulo": "Competência cinco"}]
    math = [a for a in seed["aulas"] if a["area"] == "matematica"]
    assert [a["ordem"] for a in math] == [1, 2, 3] and [a["assunto"] for a in math] == ["porcentagem", "porcentagem", "funcoes"]
    assert all(not a["revisada"] and a["publicada"] for a in seed["aulas"])
    assert len(seed["habilidades"]) == 3 and seed["meta"]["matriz"]["documento"] == "Matriz (teste)"


@pytest.mark.parametrize("mutate, expected", [
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(youtube="curto"), "11 caracteres"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(youtube="https://youtu.be/abc"), "11 caracteres"),
    (lambda c: c["areas"][1]["assuntos"][1]["aulas"][0].update(youtube=vid(2)), "já foi usado"),
    (lambda c: c["areas"][1]["assuntos"][0].update(habilidades=["H99"]), "H99 não existe"),
    (lambda c: c["areas"][0]["assuntos"][0].update(habilidades=["H1"]), "habilidade H1 não existe"),      # Linguagens: Matriz não importada
    (lambda c: c["areas"][4]["assuntos"][0].update(habilidades=["H1"]), "não tem habilidades da Matriz importadas"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"].clear(), "pelo menos uma aula"),
    (lambda c: c["areas"].pop(), "faltam áreas: redacao"),
    (lambda c: c["areas"][0].update(slug="fisica"), "área desconhecida"),
    (lambda c: c["areas"][1]["assuntos"][0].update(slug="Porcentagem Juros"), "`slug` inválido"),
    (lambda c: c["areas"][1]["assuntos"][1].update(slug="porcentagem"), "assunto repetido"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(revisada=True), "exige `revisado_por`"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(duracao_min=0), "duracao_min"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(inicio_seg=-1), "inicio_seg"),
    (lambda c: c["areas"][1]["assuntos"][0]["aulas"][0].update(canal=""), "canal"),
    (lambda c: c["areas"][1]["assuntos"][0].update(descricao="curta"), "descricao"),
    (lambda c: c["areas"][4]["assuntos"][0].update(competencias_redacao=[9]), "competência de redação inválida"),
    (lambda c: c["areas"][1]["assuntos"][0].update(competencias_redacao=[1]), "só vale na área redacao"),
])
def test_invalid_content_is_refused_with_a_clear_reason(conn, mutate, expected):
    assert expected in errors_of(conn, mutate)


def test_reviewed_video_needs_a_reviewer_name_and_then_passes(conn):
    c = content()
    c["areas"][1]["assuntos"][0]["aulas"][0].update(revisada=True, revisado_por="Rodrigo")
    seed = build_seed(conn, c, TITLES)
    assert [a["revisada"] for a in seed["aulas"] if a["area"] == "matematica"][:2] == [True, False]


def test_all_problems_are_reported_together(conn):
    msg = errors_of(conn, lambda c: (c["areas"][1]["assuntos"][0]["aulas"][0].update(youtube="x"),
                                     c["areas"][1]["assuntos"][1].update(habilidades=["H99"])))
    assert "11 caracteres" in msg and "H99" in msg


def test_write_seed_is_utf8_json(conn, tmp_path):
    out = write_seed(build_seed(conn, content(), TITLES), tmp_path / "semente.json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "Ciências da Natureza" in out.read_text(encoding="utf-8") and data["areas"][2]["slug"] == "natureza"


def test_real_content_file_is_valid_and_every_video_is_unreviewed_until_a_person_signs():
    real = ROOT / "config" / "site_conteudo.yaml"
    dbfile = ROOT / "data" / "db" / "tutor.db"
    if not dbfile.is_file():
        pytest.skip("banco do projeto não montado")
    titles = {n: v["titulo"] for n, v in load_criteria(ROOT / "config" / "redacao_criterios.yaml").competencias.items()}
    seed = build_seed(db.connect(str(dbfile)), load_content(real), titles)
    assert len(seed["aulas"]) >= 20 and len({a["youtube_id"] for a in seed["aulas"]}) == len(seed["aulas"])
    assert all(a["canal"] and a["titulo_video"] for a in seed["aulas"])
    committed = json.loads((ROOT / "site" / "database" / "semente.json").read_text(encoding="utf-8"))
    assert [a["youtube_id"] for a in committed["aulas"]] == [a["youtube_id"] for a in seed["aulas"]]    # semente em dia
