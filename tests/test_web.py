"""Testes da API web local e do modo demonstração."""
import socket
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tutor import db
from tutor.web.app import create_app

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
TODAY = date(2026, 12, 17)
SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17",
          "file_hash": "f" * 64}


@pytest.fixture()
def data_dir(tmp_path):
    (tmp_path / "db").mkdir()
    (tmp_path / "images").mkdir()
    c = db.connect(str(tmp_path / "db" / "tutor.db"))
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    n = 0
    for code in ("H1", "H2", "H3", "H4"):
        skill_id = db.add_skill(
            c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": f"Habilidade {code}"}, sid)
        for k in range(15):
            n += 1
            (tmp_path / "images" / f"{n}.png").write_bytes(b"\x89PNG fake")
            db.add_item(
                c, {"area": "MT", "ano": 2023, "numero_questao": n, "enunciado": f"q{n}",
                    "alternativas": {x: "" for x in "ABCDE"}, "gabarito": "ABCDE"[k % 5],
                    "imagem_path": f"images/{n}.png", "nu_param_b": -1.0 + 0.15 * k},
                skill_id=skill_id, source_id=sid)
    c.commit()
    c.close()
    return tmp_path


def client(data_dir, demo=False):
    app = create_app(db_path=data_dir / "db" / "tutor.db", config_path=CONFIG,
                     data_dir=data_dir, demo=demo, today=TODAY)
    return TestClient(app)


def answer_current(c, wrong=False):
    step = c.get("/api/proximo").json()
    if step["tipo"] == "explicacao":
        c.post("/api/continuar")
        step = c.get("/api/proximo").json()
    letter = "A"
    return step, c.post("/api/responder", json={"item_id": step["item"]["id"], "marcada": letter})


def test_index_page_is_served_without_external_resources(data_dir):
    html = client(data_dir).get("/").text
    assert "<html" in html and "Tutor Enem" in html
    assert "src=\"http" not in html and "href=\"http" not in html
    for bad in ("cdn.", "googleapis", "unpkg", "jsdelivr"):
        assert bad not in html


def test_next_step_never_leaks_the_answer_key(data_dir):
    c = client(data_dir)
    step = c.get("/api/proximo").json()
    assert step["tipo"] == "explicacao" and step["fonte"]["document"] == "Matriz (teste)"
    c.post("/api/continuar")
    step = c.get("/api/proximo").json()
    assert step["tipo"] == "pratica" and "gabarito" not in str(step).lower()
    assert step["item"]["imagem"].startswith("/imagens/")


def test_pending_step_is_stable_across_reloads(data_dir):
    c = client(data_dir)
    c.get("/api/proximo"); c.post("/api/continuar")
    first = c.get("/api/proximo").json()
    assert c.get("/api/proximo").json() == first        # recarregar a página não troca a questão


def test_answer_returns_level_1_feedback_and_persists(data_dir):
    c = client(data_dir)
    step, r = answer_current(c)
    assert r.status_code == 200
    fb = r.json()
    assert set(fb) >= {"correta", "marcada", "gabarito", "habilidade", "imagem", "dominio", "videos"}
    assert fb["habilidade"]["fonte"]["locator"] == "p. 13"
    assert fb["gabarito"] in "ABCDE" and fb["imagem"].startswith("/imagens/")
    check = db.connect(str(data_dir / "db" / "tutor.db"))
    assert check.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == 1


def test_answer_must_match_the_current_question_and_be_valid(data_dir):
    c = client(data_dir)
    step = c.get("/api/proximo").json()
    c.post("/api/continuar")
    step = c.get("/api/proximo").json()
    assert c.post("/api/responder", json={"item_id": 999999, "marcada": "A"}).status_code == 409
    assert c.post("/api/responder", json={"item_id": step["item"]["id"], "marcada": "Z"}).status_code == 400


def test_image_is_served_and_path_traversal_is_blocked(data_dir):
    c = client(data_dir)
    assert c.get("/imagens/1.png").status_code == 200
    assert c.get("/imagens/..%2Fdb%2Ftutor.db").status_code in (400, 404)


def test_today_progress_plan_and_mastery(data_dir):
    c = client(data_dir)
    answer_current(c)
    h = c.get("/api/hoje").json()
    assert h["pratica"] == 1 and h["meta_questoes"] == 20 and h["habilidades"] == 4 and h["demo"] is False
    plan = c.get("/api/plano").json()
    assert len(plan["dias"]) == 7 and "adiadas" in plan
    assert all("descricao" in e for d in plan["dias"] for e in d["entradas"])
    dom = c.get("/api/dominio").json()
    assert len(dom) == 4 and all(0 <= s["dominio"] <= 1 for s in dom)


def test_replan_writes_the_plan(data_dir):
    c = client(data_dir)
    assert c.post("/api/replanejar", json={"amanha": False}).status_code == 200
    check = db.connect(str(data_dir / "db" / "tutor.db"))
    assert check.execute("SELECT COUNT(*) FROM study_plan").fetchone()[0] > 0


def test_reset_is_forbidden_outside_demo_mode(data_dir):
    assert client(data_dir).post("/api/reiniciar").status_code == 403


def test_demo_mode_never_writes_to_disk_and_resets(data_dir):
    path = data_dir / "db" / "tutor.db"
    before = path.read_bytes()
    c = client(data_dir, demo=True)
    h = c.get("/api/hoje").json()
    assert h["demo"] is True and h["revisoes_vencidas"] > 0      # perfil de exemplo já tem caderno de erros
    for _ in range(5):
        answer_current(c)
    c.post("/api/replanejar", json={"amanha": False})
    assert path.read_bytes() == before                          # nada gravado no banco real
    assert c.post("/api/reiniciar").status_code == 200
    again = c.get("/api/hoje").json()
    assert again["pratica"] == 0                                # reiniciou o dia


def test_demo_profile_is_deterministic(data_dir):
    a = client(data_dir, demo=True).get("/api/dominio").json()
    b = client(data_dir, demo=True).get("/api/dominio").json()
    assert a == b and any(s["dominio"] > 0.25 for s in a)


def test_whole_flow_works_with_network_disabled(data_dir, monkeypatch):
    c = client(data_dir)

    real_connect, real_getaddrinfo = socket.socket.connect, socket.getaddrinfo
    local = ("127.0.0.1", "::1", "localhost")      # o próprio laço de eventos usa loopback

    def guarded_connect(self, address):
        if address[0] not in local:
            raise AssertionError(f"tentativa de acesso à rede: {address}")
        return real_connect(self, address)

    def guarded_getaddrinfo(host, *a, **k):
        if host not in local:
            raise AssertionError(f"tentativa de resolver nome: {host}")
        return real_getaddrinfo(host, *a, **k)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
    for _ in range(12):
        step = c.get("/api/proximo").json()
        if step["tipo"] == "explicacao":
            c.post("/api/continuar"); continue
        assert c.post("/api/responder", json={"item_id": step["item"]["id"], "marcada": "B"}).status_code == 200
    assert c.get("/api/plano").status_code == 200


def test_videos_appear_with_explanation_and_on_errors_only(data_dir):
    from tutor.knowledge.videos import load_videos
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    load_videos(conn, {"revisado_por": "teste", "videos": [{
        "titulo": "Vídeo H1", "canal": "Canal", "url": "https://www.youtube.com/watch?v=abc",
        "inicio_s": 65, "fim_s": 300, "habilidades": ["H1"], "licenca": "padrão do YouTube; só link",
        "acessado_em": "2026-12-17"}]}, "MT")
    conn.close()
    c = client(data_dir)
    step = c.get("/api/proximo").json()
    assert step["tipo"] == "explicacao" and step["skill"] == "MT-H1"
    assert step["videos"][0]["url"].endswith("watch?v=abc&t=65")
    c.post("/api/continuar")
    step = c.get("/api/proximo").json()
    item = step["item"]["id"]
    gab = db.connect(str(data_dir / "db" / "tutor.db")).execute(
        "SELECT gabarito FROM items WHERE id=?", (item,)).fetchone()[0]
    wrong = c.post("/api/responder", json={"item_id": item, "marcada": "A" if gab != "A" else "B"}).json()
    assert wrong["videos"]


# ---------------------------------------------------------------- provão
def test_exam_flow_through_the_api(data_dir):
    c = client(data_dir)
    st = c.get("/api/provao/estado").json()
    assert st["aberto"] is None and st["anos"] == [2023] and st["prontidao"]["pronto"] is False
    ex = c.post("/api/provao/iniciar", json={"modo": "diagnostico"}).json()
    assert ex["itens"] and "gabarito" not in str(ex).lower() and ex["limite_min"] == 40
    assert c.post("/api/provao/iniciar", json={"modo": "montado"}).status_code == 400   # já há um aberto
    first = ex["itens"][0]["item_id"]
    assert c.post("/api/provao/marcar", json={"item_id": first, "marcada": "C"}).status_code == 200
    assert c.post("/api/provao/marcar", json={"item_id": 999999, "marcada": "C"}).status_code == 400
    assert c.get("/api/provao/estado").json()["aberto"]["itens"][0]["marcada"] == "C"   # sobrevive ao recarregar
    rep = c.post("/api/provao/encerrar").json()
    assert rep["questoes"] == len(ex["itens"]) and rep["em_branco"] == rep["questoes"] - 1
    assert c.get(f"/api/provao/relatorio/{rep['id']}").json()["acertos"] == rep["acertos"]
    assert c.get("/api/provao/estado").json()["historico"][0]["id"] == rep["id"]
    assert c.post("/api/provao/encerrar").status_code == 409
    assert c.get("/api/provao/relatorio/999").status_code == 404


def test_exam_updates_the_study_state_shown_in_the_app(data_dir):
    c = client(data_dir)
    c.post("/api/provao/iniciar", json={"modo": "oficial", "ano": 2023})
    items = c.get("/api/provao/estado").json()["aberto"]["itens"]
    for it in items[:10]:
        c.post("/api/provao/marcar", json={"item_id": it["item_id"], "marcada": "A"})
    c.post("/api/provao/encerrar")
    dom = c.get("/api/dominio").json()
    assert any(s["dominio"] != 0.2 for s in dom)          # o motor em memória foi recarregado


def test_search_endpoint_returns_sources_and_refuses_without_base(data_dir):
    c = client(data_dir)
    ok = c.get("/api/buscar", params={"q": "Habilidade H2"}).json()
    assert ok["resultados"] and ok["resultados"][0]["fonte"]["document"] == "Matriz (teste)"
    no = c.get("/api/buscar", params={"q": "receita de bolo de cenoura com cobertura"}).json()
    assert no["resultados"] == [] and "base" in no["mensagem"]
    assert c.get("/api/buscar").json()["resultados"] == []


def test_feedback_exposes_generated_explanations_with_label(data_dir):
    c = client(data_dir)
    c.get("/api/proximo"); c.post("/api/continuar")
    item = c.get("/api/proximo").json()["item"]["id"]
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (item,)).fetchone()[0]
    wrong = [k for k in "ABCDE" if k != gab][0]
    meta = {"model": "t:m", "generated_at": "2026-12-18", "snippets_used": ["x"], "reviewed": False}
    db.add_explanation(conn, texto="Explicação de teste da correta.", origem="gerada", source_id=1,
                       item_id=item, generated=meta)
    db.add_alt_explanation(conn, item_id=item, alternativa=wrong, texto="Explicação de teste da errada.",
                           origem="gerada", source_id=1, generated=meta)
    conn.close()
    fb = c.post("/api/responder", json={"item_id": item, "marcada": wrong}).json()
    assert "não revisada" in fb["explicacoes"]["correta"]["rotulo"]
    assert fb["explicacoes"]["marcada"]["alternativa"] == wrong


# ---------------------------------------------------------------- redação
ESSAY = ("A desigualdade no acesso a documentos básicos revela falhas históricas na atuação estatal brasileira. "
         "Portanto, medidas coordenadas entre governo e sociedade civil precisam ser implementadas com urgência.\n") * 6


class _Reader:
    nome, modelo, tipo = "falso", "m1", "local"

    def __init__(self):
        import json as _j
        comp = {str(n): {"nota": 120, "justificativa": "j", "trechos_com_desvios": [], "pontos_fortes": "p", "dicas": "d"}
                for n in range(1, 6)}
        self.raw = _j.dumps({"competencias": comp})

    def generate(self, prompt, **kw):
        return self.raw


def essay_client(data_dir, demo=False, factory=None):
    app = create_app(db_path=data_dir / "db" / "tutor.db", config_path=CONFIG, data_dir=data_dir, demo=demo,
                     today=TODAY, essay_provider_factory=factory)
    return TestClient(app)


def test_essay_criteria_and_layer_one(data_dir):
    c = essay_client(data_dir)
    crit = c.get("/api/redacao/criterios").json()
    assert len(crit["competencias"]) == 5 and "citada a fonte" in crit["fonte"]["license"]
    r = c.post("/api/redacao/analisar", json={"texto": ESSAY}).json()
    assert r["linhas_total"] > 7 and r["alertas"] == []
    short = c.post("/api/redacao/analisar", json={"texto": "Curto."}).json()
    assert any("até 7 linhas" in a for a in short["alertas"])
    assert c.post("/api/redacao/analisar", json={"texto": "  "}).status_code == 400
    assert c.post("/api/redacao/analisar", json={"texto": "x" * 21000}).status_code == 400


def test_self_assessment_is_saved_locally_but_not_in_demo(data_dir):
    niveis = {"1": 160, "2": 120, "3": 120, "4": 160, "5": 80}
    c = essay_client(data_dir)
    r = c.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": niveis}).json()
    assert r["total"] == 640 and r["salvo"] is True
    assert db.connect(str(data_dir / "db" / "tutor.db")).execute("SELECT COUNT(*) FROM essays").fetchone()[0] == 1
    assert c.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": {**niveis, "1": 100}}).status_code == 400
    before = (data_dir / "db" / "tutor.db").read_bytes()
    d = essay_client(data_dir, demo=True)
    assert d.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": niveis}).json()["salvo"] is False
    assert (data_dir / "db" / "tutor.db").read_bytes() == before


def test_ai_is_off_by_default_and_in_demo_and_needs_a_provider(data_dir, monkeypatch):
    monkeypatch.delenv("TUTOR_ESSAY_PROVIDER", raising=False)
    c = essay_client(data_dir)
    assert c.get("/api/redacao/ia/estado").json()["disponivel"] is False
    assert c.post("/api/redacao/ia", json={"texto": ESSAY}).status_code == 503
    d = essay_client(data_dir, demo=True, factory=_Reader)
    assert d.get("/api/redacao/ia/estado").json()["disponivel"] is False
    assert d.post("/api/redacao/ia", json={"texto": ESSAY}).status_code == 403


def test_ai_feedback_without_validation_has_no_grade_and_with_validation_has(data_dir):
    c = essay_client(data_dir, factory=_Reader)
    st_ = c.get("/api/redacao/ia/estado").json()
    assert st_["disponivel"] and st_["validado"] is False and "não é a nota do Inep" in st_["aviso"]
    r = c.post("/api/redacao/ia", json={"texto": ESSAY}).json()
    assert r["nota"] is None and r["feedback"]["1"]["dicas"] == ["d", "d"] and "analise" in r
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    conn.execute("INSERT INTO providers (nome, tipo, modelo, validado_redacao) VALUES ('falso','local','m1',1)")
    conn.commit(); conn.close()
    r2 = c.post("/api/redacao/ia", json={"texto": ESSAY}).json()
    assert r2["nota"]["total"] == 600.0 and r2["aviso"].startswith("Nota estimada por IA")


def test_ai_over_an_api_requires_consent(data_dir):
    from tutor.providers import ProviderConfig, build_provider
    sent = []
    import json as _j
    comp = {str(n): {"nota": 120, "justificativa": "j", "trechos_com_desvios": [], "pontos_fortes": "p", "dicas": "d"} for n in range(1, 6)}

    def factory():
        cfg = ProviderConfig("api1", "api", "openai", "https://x.test", "m", "K")
        return build_provider(cfg, env={"K": "s"}, enabled=True,
                              transport=lambda u, h, b, t: sent.append(b) or {"choices": [{"message": {"content": _j.dumps({"competencias": comp})}}]})

    c = essay_client(data_dir, factory=factory)
    assert c.get("/api/redacao/ia/estado").json()["envia_texto_para_fora"] is True
    assert c.post("/api/redacao/ia", json={"texto": ESSAY}).status_code == 403 and sent == []
    assert c.post("/api/redacao/ia", json={"texto": ESSAY, "consentimento": True}).status_code == 200 and len(sent) == 2


def test_malformed_model_answer_is_a_clear_error(data_dir):
    class Bad(_Reader):
        def generate(self, prompt, **kw):
            return "não sei"
    assert essay_client(data_dir, factory=Bad).post("/api/redacao/ia", json={"texto": ESSAY}).status_code == 422


def test_essay_endpoints_expose_official_guidance_zero_list_and_tangencial_rule(data_dir):
    c = essay_client(data_dir)
    crit = c.get("/api/redacao/criterios").json()
    o = crit["orientacoes"]
    assert len(o["situacoes_nota_zero"]) == 12 and o["situacoes_que_a_ia_aponta"] == [1, 2, 7, 8, 9, 10]
    assert "40 pontos" in o["regra_tangenciamento"] and set(o["competencias"]) == {"1", "2", "3", "4", "5"}
    niveis = {"1": 160, "2": 160, "3": 120, "4": 160, "5": 120}
    r = c.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": niveis, "situacoes_zero": [7], "tangencia": True}).json()
    assert r["total"] == 440 and len(r["ajustes"]) == 3 and r["possivel_nota_zero"] and r["situacoes_zero"] == [7]
    assert c.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": niveis, "situacoes_zero": [40]}).status_code == 400


def test_ai_answer_carries_zero_situations_and_the_prompt_has_the_guidance(data_dir):
    import json as _j
    seen = []

    class Flagger(_Reader):
        def generate(self, prompt, **kw):
            seen.append(prompt)
            comp = {str(n): {"nota": 120, "justificativa": "j", "trechos_com_desvios": [], "pontos_fortes": "p", "dicas": "d"} for n in range(1, 6)}
            return _j.dumps({"competencias": comp, "tangencia_tema": True,
                             "situacoes_nota_zero": [{"numero": 2, "trecho": "", "motivo": "texto narrativo"}]})

    r = essay_client(data_dir, factory=Flagger).post("/api/redacao/ia", json={"texto": ESSAY}).json()
    assert r["situacoes_nota_zero"][0]["numero"] == 2 and r["situacoes_nota_zero"][0]["leituras"] == 2
    assert r["tangencia_tema"] == 2 and len(r["ajustes"]) == 6 and r["nota"] is None
    assert len(seen) == 2 and all("Orientações oficiais da Cartilha" in p for p in seen)


# ------------------------------------------------- modo sem imagens de questões (D27)
LINK = "https://download.inep.gov.br/enem/provas_e_gabaritos/2023_PV_impresso_D2_CD5.pdf"


def no_image_client(data_dir, demo=False):
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    src = db.add_source(conn, {"document": "Enem 2023, prova impressa do 2º dia (2023_PV_impresso_D2_CD5.pdf)", "locator": LINK,
                               "year": 2023, "license": "A CONFIRMAR", "accessed_at": "2026-12-17", "file_hash": "9" * 64})
    conn.execute("UPDATE items SET source_id=?, enunciado='geladeira com desconto de porcentagem na loja de eletrodomésticos' WHERE id=1", (src,))
    conn.commit(); conn.close()
    app = create_app(db_path=data_dir / "db" / "tutor.db", config_path=CONFIG, data_dir=data_dir, demo=demo, today=TODAY, no_images=True)
    return TestClient(app)


def test_no_images_mode_serves_no_image_route_and_gives_the_official_link(data_dir):
    c = no_image_client(data_dir)
    assert c.get("/imagens/1.png").status_code == 404
    assert c.get("/api/hoje").json()["sem_imagens"] is True
    c.get("/api/proximo"); c.post("/api/continuar")
    item = c.get("/api/proximo").json()["item"]
    assert item["imagem"] is None and item["link_prova"] in (LINK, None)
    row = db.connect(str(data_dir / "db" / "tutor.db")).execute("SELECT source_id FROM items WHERE id=?", (item["id"],)).fetchone()
    fb = c.post("/api/responder", json={"item_id": item["id"], "marcada": "A"}).json()
    assert fb["imagem"] is None and fb["explicacoes"] is None
    assert "distribuicao_pct" in fb                     # as estatísticas continuam


def test_no_images_mode_in_the_exam_and_the_normal_mode_still_has_images(data_dir):
    c = no_image_client(data_dir)
    ex = c.post("/api/provao/iniciar", json={"modo": "oficial", "ano": 2023}).json()
    assert all(i["imagem"] is None for i in ex["itens"]) and any(i["link_prova"] == LINK for i in ex["itens"])
    normal = client(data_dir)
    assert normal.get("/imagens/2.png").status_code == 200 and normal.get("/api/hoje").json()["sem_imagens"] is False


def test_no_images_mode_hides_question_text_from_the_search(data_dir):
    c = no_image_client(data_dir)
    assert c.get("/api/buscar", params={"q": "geladeira desconto porcentagem"}).json()["resultados"] == []
    normal = client(data_dir).get("/api/buscar", params={"q": "geladeira desconto porcentagem"}).json()
    assert any(r["tipo"] == "questao" for r in normal["resultados"])


def test_environment_variable_turns_the_mode_on(data_dir, monkeypatch):
    monkeypatch.setenv("DEMO_NO_IMAGES", "1")
    app = create_app(db_path=data_dir / "db" / "tutor.db", config_path=CONFIG, data_dir=data_dir, today=TODAY)
    assert TestClient(app).get("/imagens/1.png").status_code == 404


def test_demo_does_not_inherit_exams_or_essays_from_the_real_database(data_dir):
    """O modo demonstração promete não expor dado pessoal: um provão aberto ou uma redação salva no banco
    real não podem aparecer na demonstração."""
    real = client(data_dir)
    real.post("/api/provao/iniciar", json={"modo": "diagnostico"})                    # deixa um provão aberto no arquivo
    real.post("/api/redacao/autoavaliar", json={"texto": ESSAY, "niveis": {"1": 120, "2": 120, "3": 120, "4": 120, "5": 120}})
    conn = db.connect(str(data_dir / "db" / "tutor.db"))
    assert conn.execute("SELECT COUNT(*) FROM mock_exams WHERE fim IS NULL").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM essays").fetchone()[0] == 1
    conn.close()
    demo = client(data_dir, demo=True)
    assert demo.get("/api/provao/estado").json()["aberto"] is None
    assert demo.post("/api/provao/iniciar", json={"modo": "diagnostico"}).status_code == 200   # não há provão herdado
