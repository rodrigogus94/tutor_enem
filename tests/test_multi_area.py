"""Questões das quatro áreas e visual do app igual ao do site de estudos (D41)."""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tutor import db
from tutor import exam as exam_mod
from tutor.config import load_thresholds
from tutor.ingest.matriz import AREA_ORDER, EXPECTED_COMPETENCES, check_area_skills, parse_skills
from tutor.session import StudySession
from tutor.web.app import create_app

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "limiares.yaml"
STATIC = ROOT / "src" / "tutor" / "web" / "static"
SITE_CSS = ROOT / "site" / "public" / "assets" / "css"
TODAY = date(2026, 12, 19)
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026, "license": "citando a fonte", "accessed_at": "2026-12-19", "file_hash": "e" * 64}
AREAS = {"LC": "Linguagens", "CH": "Humanas", "CN": "Natureza", "MT": "Matemática"}


@pytest.fixture()
def data_dir(tmp_path):
    (tmp_path / "db").mkdir()
    (tmp_path / "images").mkdir()
    c = db.connect(str(tmp_path / "db" / "tutor.db"))
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    n = 0
    for area in AREAS:
        for code in ("H1", "H2", "H3"):
            skill = db.add_skill(c, {"area": area, "competencia": 1, "codigo": code, "descricao": f"Habilidade {area} {code}"}, sid)
            for k in range(12):
                n += 1
                (tmp_path / "images" / f"{n}.png").write_bytes(b"\x89PNG fake")
                db.add_item(c, {"area": area, "ano": 2023, "numero_questao": n, "enunciado": f"q{n}", "alternativas": {x: "" for x in "ABCDE"},
                                "gabarito": "ABCDE"[k % 5], "imagem_path": f"images/{n}.png", "nu_param_b": -1.0 + 0.15 * k}, skill_id=skill, source_id=sid)
    c.commit()
    c.close()
    return tmp_path


def client(data_dir, **kw):
    return TestClient(create_app(db_path=data_dir / "db" / "tutor.db", config_path=CONFIG, data_dir=data_dir, today=TODAY, **kw))


# ------------------------------------------------------------------ a Matriz das quatro áreas
def _page(comp_count: int) -> str:
    out, h = [], 0
    for comp in range(1, comp_count + 1):
        out.append(f"Competência de área {comp}")
        for _ in range(30 // comp_count + (1 if comp <= 30 % comp_count else 0)):
            h += 1
            out.append(f"H{h} – Habilidade número {h} descrita com texto suficiente para o teste.")
    return "\n".join(out)


def test_matriz_de_cada_area_tem_30_habilidades_em_ordem():
    for area, n in EXPECTED_COMPETENCES.items():
        skills = parse_skills([_page(n)], area)
        check_area_skills(skills, area)
        assert len(skills) == 30 and skills[0]["area"] == area and max(s["competencia"] for s in skills) == n
    assert AREA_ORDER == ("LC", "MT", "CN", "CH")


def test_extracao_inesperada_da_matriz_para_com_mensagem_clara():
    with pytest.raises(ValueError, match="competências"):
        check_area_skills(parse_skills([_page(5)], "CH"), "CH")                         # CH tem 6, não 5
    with pytest.raises(ValueError, match="H1 a H30"):
        check_area_skills(parse_skills([_page(9)[: len(_page(9)) // 2]], "LC"), "LC")


# ------------------------------------------------------------------ a sessão e a API por área
def test_a_sessao_pode_ser_restrita_a_uma_area(data_dir):
    c = db.connect(str(data_dir / "db" / "tutor.db"))
    s = StudySession(c, load_thresholds(CONFIG), today=TODAY)
    for area in AREAS:
        for _ in range(3):
            step = s.next_step(area)
            assert step["skill"].startswith(area + "-")
            if step["tipo"] == "pratica":
                s.answer(step["item_id"], "A")
    assert {s.next_step()["skill"].split("-")[0] for _ in range(1)} <= set(AREAS)


def test_api_lista_as_areas_e_filtra_o_proximo_passo(data_dir):
    c = client(data_dir)
    areas = c.get("/api/areas").json()["areas"]
    assert [a["codigo"] for a in areas] == ["LC", "CH", "CN", "MT"] and all(a["questoes"] == 36 and a["habilidades"] == 3 for a in areas)
    assert areas[0]["curto"] == "Linguagens" and areas[0]["anos"] == [2023]
    for area in AREAS:
        step = c.get(f"/api/proximo?area={area}").json()
        assert step["skill"].startswith(area + "-") and (step["tipo"] == "explicacao" or step["item"]["area"] == area)
        if step["tipo"] == "explicacao":
            c.post("/api/continuar")
            step = c.get(f"/api/proximo?area={area}").json()
        assert step["item"]["area"] == area and "gabarito" not in step["item"]
    assert c.get("/api/proximo?area=XX").status_code == 400
    assert c.get("/api/proximo?area=todas").status_code == 200


def test_trocar_de_area_descarta_o_passo_em_aberto_da_outra(data_dir):
    c = client(data_dir)
    first = c.get("/api/proximo?area=MT").json()
    assert first["skill"].startswith("MT-")
    other = c.get("/api/proximo?area=LC").json()
    assert other["skill"].startswith("LC-")


def test_dominio_vem_com_area_e_competencia(data_dir):
    rows = client(data_dir).get("/api/dominio").json()
    assert {r["area"] for r in rows} == set(AREAS) and all("competencia" in r for r in rows)


def test_link_do_site_so_aparece_se_configurado(data_dir, monkeypatch):
    monkeypatch.delenv("TUTOR_SITE_URL", raising=False)
    assert client(data_dir).get("/api/areas").json()["site_url"] is None
    monkeypatch.setenv("TUTOR_SITE_URL", "http://127.0.0.1:8080/")
    assert client(data_dir).get("/api/areas").json()["site_url"] == "http://127.0.0.1:8080/"


# ------------------------------------------------------------------ provão por área
def test_provao_de_cada_area_usa_so_as_questoes_dela_e_o_relatorio_fica_na_area(data_dir):
    c = client(data_dir)
    for area in ("LC", "CN"):
        est = c.get(f"/api/provao/estado?area={area}").json()
        assert est["area"] == area and est["anos"] == [2023]
        ex = c.post("/api/provao/iniciar", json={"modo": "oficial", "ano": 2023, "area": area}).json()
        assert ex["area"] == area and len(ex["itens"]) == 36 and {i["area"] for i in ex["itens"]} == {area}
        for it in ex["itens"][:5]:
            c.post("/api/provao/marcar", json={"item_id": it["item_id"], "marcada": "A"})
        rep = c.post("/api/provao/encerrar").json()
        assert rep["area"] == area and rep["questoes"] == 36 and all(h["skill"].startswith(area + "-") for h in rep["por_habilidade"])
    hist = c.get("/api/provao/estado?area=LC").json()["historico"]
    assert [h["area"] for h in hist] == ["LC", "CN"]
    assert c.get(f"/api/provao/relatorio/{hist[1]['id']}").json()["area"] == "CN"
    assert c.post("/api/provao/iniciar", json={"modo": "oficial", "ano": 2023, "area": "ZZ"}).status_code == 400


def test_provao_montado_so_sorteia_da_area_pedida(data_dir):
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    ex = exam_mod.start_exam(conn, load_thresholds(CONFIG), "montado", datetime(2026, 12, 19, 9, 0), n=20, area="CH")
    areas = {r[0] for r in conn.execute("SELECT i.area FROM mock_exam_items m JOIN items i ON i.id=m.item_id WHERE m.mock_exam_id=?", (ex["id"],))}
    assert areas == {"CH"} and ex["area"] == "CH"
    with pytest.raises(exam_mod.ExamError):
        exam_mod.start_exam(conn, load_thresholds(CONFIG), "montado", datetime(2026, 12, 19, 9, 0), area="XX")


def test_banco_antigo_ganha_a_coluna_area_com_padrao_matematica(tmp_path):
    import sqlite3
    p = tmp_path / "antigo.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE mock_exams (id INTEGER PRIMARY KEY, modo TEXT NOT NULL, data TEXT NOT NULL, nota_por_area TEXT, estimativa_tri TEXT)")
    con.execute("INSERT INTO mock_exams (modo, data) VALUES ('montado', '2026-12-01')")
    con.commit()
    con.close()
    c = db.connect(str(p))
    db.init_db(c)
    assert c.execute("SELECT area FROM mock_exams").fetchone()[0] == "MT"


# ------------------------------------------------------------------ mesmo visual do site de estudos
def test_app_de_questoes_usa_os_mesmos_arquivos_de_estilo_do_site():
    for nome in ("tokens.css", "componentes.css"):
        assert (STATIC / nome).read_bytes() == (SITE_CSS / nome).read_bytes(), f"{nome} do app diverge do do site: copie o do site de novo"
    assert (STATIC / "tema.js").read_bytes() == (ROOT / "site/public/assets/js/tema.js").read_bytes()
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert [m for m in re.findall(r'href="/static/([a-z]+\.css)"', html)] == ["tokens.css", "componentes.css", "app.css"]


def test_app_de_questoes_tem_a_mesma_estrutura_com_menu_lateral_a_esquerda():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for must in ('class="app"', 'class="app__topo"', 'class="app__lateral"', 'class="app__principal"', 'class="app__rodape"', 'class="menu-movel"', 'class="tema-btn"'):
        assert must in html, must
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    assert "grid-template-columns: 15rem" in css and not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css), "nenhuma cor fixa: tudo vem dos tokens"
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "Página inicial" in js and "site_url" in js and "/api/areas" in js


def test_site_de_estudos_tem_pagina_inicial_no_menu_lateral():
    layout = (ROOT / "site/app/layout.php").read_text(encoding="utf-8")
    assert "'inicio'     => [u('index.php'), 'Página inicial']" in layout
