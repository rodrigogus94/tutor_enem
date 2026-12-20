"""Prática de questões por área e por assunto (D46): o app aceita várias áreas e um assunto; o site monta os links e valida o que volta."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from tests.test_multi_area import AREAS, CONFIG, TODAY, client, data_dir   # noqa: F401  (fixtures e ajudantes do banco de teste)
from tutor import db
from tutor.config import load_thresholds
from tutor.session import StudySession
from tutor.web.app import csv_values

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "tutor" / "web" / "static"


def _session(data_dir):
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    return StudySession(conn, load_thresholds(CONFIG), today=TODAY)


# ------------------------------------------------------------------ sessão
def test_focus_on_skills_never_explains_and_stays_inside_the_chosen_skills(data_dir):
    s = _session(data_dir)
    wanted = {"MT-H1", "MT-H2"}
    seen = set()
    for _ in range(8):
        step = s.next_step(skills=wanted, explain=False)
        assert step["tipo"] in ("pratica", "revisao") and step["skill"] in wanted
        seen.add(step["skill"])
        item = step["item_id"]
        s.answer(item, "A")
    assert seen <= wanted


def test_without_focus_the_engine_still_explains_first(data_dir):
    s = _session(data_dir)
    assert s.next_step(area="MT")["tipo"] == "explicacao"                       # o comportamento de antes não mudou


def test_several_areas_at_once(data_dir):
    s = _session(data_dir)
    chosen = {"MT", "CN"}
    for _ in range(6):
        step = s.next_step(areas=chosen, explain=False)
        assert step["skill"].split("-")[0] in chosen
        s.answer(step["item_id"], "B")


def test_when_new_questions_of_the_topic_end_the_student_reviews_the_ones_already_done_wrong_first(data_dir):
    s = _session(data_dir)
    wanted = {"CH-H1"}
    answered = []
    for _ in range(12):                                       # o banco de teste tem 12 questões por habilidade
        step = s.next_step(skills=wanted, explain=False)
        answered.append(step["item_id"])
        s.answer(step["item_id"], "A")
    assert len(set(answered)) == 12
    again = None
    for _ in range(3):                                        # depois de esgotar as novas: repetição, nunca "fim"
        again = s.next_step(skills=wanted, explain=False)
        assert again is not None and again["skill"] in wanted and again["item_id"] in answered
    assert again.get("repeticao") is True or again["tipo"] == "revisao"


# ------------------------------------------------------------------ API
def test_api_accepts_comma_and_repeated_params():
    assert csv_values(["MT,CN"]) == ["MT", "CN"] and csv_values(["MT", "CN", "MT"]) == ["MT", "CN"] and csv_values(None) == [] and csv_values([" ,, "]) == []


def test_api_proximo_by_areas_and_by_topic(data_dir):
    c = client(data_dir)
    for _ in range(5):
        r = c.get("/api/proximo", params={"areas": "MT,CN"}).json()
        assert r["skill"].split("-")[0] in ("MT", "CN")
        if r["tipo"] != "explicacao":
            c.post("/api/responder", json={"item_id": r["item"]["id"], "marcada": "A"})
        else:
            c.post("/api/continuar")
    r = c.get("/api/proximo", params=[("habilidades", "LC-H2"), ("habilidades", "LC-H3")]).json()
    assert r["tipo"] == "pratica" and r["skill"] in ("LC-H2", "LC-H3")             # sem passo de explicação, mesmo com o domínio zerado
    r2 = c.get("/api/proximo", params={"habilidades": "LC-H2,LC-H3"}).json()
    assert r2["skill"] == r["skill"]                                               # o passo em aberto é o mesmo (e continua valendo)


def test_api_changing_the_focus_drops_the_open_step(data_dir):
    c = client(data_dir)
    a = c.get("/api/proximo", params={"habilidades": "MT-H1"}).json()
    b = c.get("/api/proximo", params={"habilidades": "CH-H2"}).json()
    assert a["skill"] == "MT-H1" and b["skill"] == "CH-H2"
    d = c.get("/api/proximo", params={"areas": "LC"}).json()
    assert d["skill"].startswith("LC-")


def test_api_rejects_bad_areas_and_ignores_unknown_skills(data_dir):
    c = client(data_dir)
    assert c.get("/api/proximo", params={"areas": "XX"}).status_code == 400
    r = c.get("/api/proximo", params={"habilidades": "MT-H99,ZZ-H1"}).json()
    assert r == {"tipo": "fim", "motivo": "sem_habilidades"}
    assert c.get("/api/proximo", params={"habilidades": "MT-H1", "areas": "CN"}).json()["motivo"] == "sem_habilidades"    # fora das áreas escolhidas


def test_old_single_area_param_still_works(data_dir):
    c = client(data_dir)
    r = c.get("/api/proximo", params={"area": "CH"}).json()
    assert r["skill"].startswith("CH-")


# ------------------------------------------------------------------ interface do app
def test_app_page_has_the_practice_banner_and_a_multi_select_area_filter():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert 'id="foco"' in html
    assert "saveAreas" in js and "areaSel.has(" in js and "Escolha as áreas das questões" in js          # várias áreas ao mesmo tempo
    assert "new URL(path, SITE)" in js                                                                    # o endereço de volta vem do servidor, não do link
    assert "evil" not in js and "location.href =" not in js                                              # nada navega para endereço vindo da URL


def test_back_links_only_take_a_site_path(data_dir):
    """`voltar` e `proxima` valem só como CAMINHO ("/aula.php?id=3"); o regex do app recusa endereço completo, "//" e barra invertida."""
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    m = re.search(r"const siteLink = path => \(SITE && typeof path === \"string\" && (/.+?/)\.test\(path\)\)", js)
    assert m, "regex de siteLink não encontrado"
    rx = re.compile(m.group(1)[1:-1].replace("(?!\\/)", "(?!/)"))
    for ok in ("/aula.php?id=3", "/biblioteca.php", "/questoes.php"):
        assert rx.match(ok), ok
    for bad in ("//evil.example/x", "https://evil.example/", "javascript:alert(1)", "/a\\b", "/a b", "evil", ""):
        assert not rx.match(bad), bad


# ------------------------------------------------------------------ mapa assunto -> habilidades
def test_practice_map_matches_the_site_content_and_the_exported_json():
    mapa = yaml.safe_load((ROOT / "config" / "pratica_assuntos.yaml").read_text(encoding="utf-8"))["assuntos"]
    content = yaml.safe_load((ROOT / "config" / "site_conteudo.yaml").read_text(encoding="utf-8"))
    for area in content["areas"]:
        for s in area["assuntos"]:
            key = f"{area['slug']}/{s['slug']}"
            if area["slug"] == "redacao":
                assert key not in mapa                                                  # redação não tem questões de múltipla escolha
                continue
            assert key in mapa and mapa[key], key
            if area["slug"] == "matematica":                                            # Matemática repete o que já estava no conteúdo do site
                assert mapa[key] == [f"MT-{h}" for h in s["habilidades"]], key
    assert json.loads((ROOT / "site" / "app" / "pratica_assuntos.json").read_text(encoding="utf-8")) == mapa
    prefixes = {"matematica": "MT", "linguagens": "LC", "natureza": "CN", "humanas": "CH"}
    for key, hab in mapa.items():
        assert all(h.startswith(prefixes[key.split("/")[0]] + "-H") for h in hab), key
