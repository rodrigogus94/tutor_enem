"""Segurança da API local: host, origem, cabeçalhos e página sem script em linha."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tutor import db
from tutor.web.app import CSP, allowed_hosts_from_env, create_app

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "tutor" / "web" / "static"
SRC = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026, "license": "reprodução permitida citando a fonte",
       "accessed_at": "2026-12-17", "file_hash": "a" * 64}


@pytest.fixture()
def client(tmp_path):
    (tmp_path / "db").mkdir()
    c = db.connect(str(tmp_path / "db" / "tutor.db")); db.init_db(c)
    sid = db.add_source(c, SRC)
    skill = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": "H1", "descricao": "d"}, sid)
    for k in range(3):
        db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 136 + k, "enunciado": f"q{k}", "alternativas": {x: "" for x in "ABCDE"},
                        "gabarito": "A", "imagem_path": f"images/{k}.png"}, skill_id=skill, source_id=sid)
    c.commit(); c.close()
    return TestClient(create_app(db_path=tmp_path / "db" / "tutor.db", data_dir=tmp_path))


def test_only_this_machine_may_talk_to_the_app_by_default(client, monkeypatch):
    assert client.get("/api/hoje").status_code == 200                                    # testserver liberado pela conftest
    assert client.get("/api/hoje", headers={"Host": "127.0.0.1:8000"}).status_code == 200
    assert client.get("/api/hoje", headers={"Host": "localhost:8000"}).status_code == 200
    assert client.get("/api/hoje", headers={"Host": "[::1]:8000"}).status_code == 200
    for evil in ("evil.example", "evil.example:8000", "127.0.0.1.evil.example"):          # DNS rebinding
        assert client.get("/api/hoje", headers={"Host": evil}).status_code == 400, evil


def test_defaults_without_configuration_are_local_only(monkeypatch):
    monkeypatch.delenv("TUTOR_ALLOWED_HOSTS", raising=False)
    assert allowed_hosts_from_env() == {"127.0.0.1", "localhost", "[::1]"}
    monkeypatch.setenv("TUTOR_ALLOWED_HOSTS", " Meu-App.onrender.com , ")
    assert "meu-app.onrender.com" in allowed_hosts_from_env()


def test_star_turns_the_host_check_off(tmp_path, monkeypatch):
    (tmp_path / "db").mkdir()
    c = db.connect(str(tmp_path / "db" / "tutor.db")); db.init_db(c); c.close()
    monkeypatch.setenv("TUTOR_ALLOWED_HOSTS", "*")
    app = TestClient(create_app(db_path=tmp_path / "db" / "tutor.db", data_dir=tmp_path))
    assert app.get("/api/provao/estado", headers={"Host": "qualquer.coisa"}).status_code == 200


def test_posts_coming_from_another_site_are_refused(client):
    url = "/api/continuar"
    assert client.post(url).status_code == 200                                                      # curl, sem Origin
    assert client.post(url, headers={"Origin": "http://testserver"}).status_code == 200            # a própria página
    assert client.post(url, headers={"Origin": "https://evil.example"}).status_code == 403          # outro site
    assert client.post(url, headers={"Origin": "null"}).status_code == 403                          # iframe isolado
    assert client.post(url, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post(url, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert client.post("/api/provao/encerrar", headers={"Origin": "https://evil.example"}).status_code == 403


def test_get_requests_with_a_foreign_origin_are_not_blocked_but_return_no_cors_permission(client):
    r = client.get("/api/hoje", headers={"Origin": "https://evil.example"})
    assert r.status_code == 200 and "access-control-allow-origin" not in r.headers          # o navegador não deixa o outro site ler


def test_security_headers_on_every_response(client):
    for path in ("/", "/api/hoje", "/static/app.js", "/nao-existe"):
        h = client.get(path).headers
        assert h["content-security-policy"] == CSP and h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer"
    assert client.get("/api/hoje").headers["cache-control"] == "no-store"
    script_src = re.search(r"script-src ([^;]+);", CSP).group(1)
    assert script_src == "'self'" and "unsafe-eval" not in CSP and "frame-ancestors 'none'" in CSP


def test_schema_and_docs_are_not_exposed(client):
    for path in ("/openapi.json", "/docs", "/redoc"):
        assert client.get(path).status_code == 404


def test_page_has_no_inline_script_or_event_handler_attributes():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    assert not re.search(r"\son[a-z]+\s*=", html)
    assert 'src="/static/app.js"' in html and 'href="/static/app.css"' in html


def test_page_code_has_no_html_injection_sinks_and_no_external_urls():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert sink not in js, sink
    for name in ("app.js", "app.css", "index.html"):
        assert not re.search(r"https?://", (STATIC / name).read_text(encoding="utf-8")), name      # nenhuma URL externa no código da página


def test_static_route_cannot_read_files_outside_the_folder(client):
    for path in ("/static/../db/tutor.db", "/static/%2e%2e/db/tutor.db", "/static/..%2fdb%2ftutor.db"):
        assert client.get(path).status_code in (400, 404)
