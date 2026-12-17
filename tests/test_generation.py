"""Geração na montagem: verificação contra o gabarito, rótulos e feedback nível 4."""
import json
from datetime import date, datetime
from pathlib import Path

import pytest

from tutor import db, generation
from tutor.config import load_thresholds
from tutor.providers import ProviderError
from tutor.session import StudySession

CONFIG = Path(__file__).resolve().parent.parent / "config" / "limiares.yaml"
NOW = datetime(2026, 12, 18, 10, 0, 0)
SOURCE = {"document": "Prova (teste)", "locator": "https://x.test/p.pdf", "year": 2023,
          "license": "A CONFIRMAR", "accessed_at": "2026-12-17", "file_hash": "c" * 64}
STEM = "Uma loja vende camisetas por R$ 40,00 cada e oferece 25% de desconto na compra de três ou mais unidades."
ALTS = {"A": "R$ 90,00", "B": "R$ 100,00", "C": "R$ 110,00", "D": "R$ 120,00", "E": "R$ 130,00"}


class FakeProvider:
    nome, modelo, tipo = "falso", "m1", "local"

    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    def generate(self, prompt, **kw):
        self.prompts.append(prompt)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def good_reply(correct="A", **over):
    wrong = [x for x in "ABCDE" if x != correct]
    d = {"alternativa_correta": correct, "por_que_correta": "Aplica-se o desconto de 25% sobre 3 x 40 = 120, resultando em 90.",
         "por_que_erradas": {k: f"Erro provável de cálculo que leva à alternativa {k}." for k in wrong}}
    d.update(over)
    return "Aqui está:\n" + json.dumps(d, ensure_ascii=False)


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    sid = db.add_source(c, SOURCE)
    skill = db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": "H1", "descricao": "Resolver problemas com porcentagem"}, sid)
    db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 136, "enunciado": STEM, "alternativas": ALTS,
                    "gabarito": "A", "imagem_path": "images/1.png", "nu_param_b": 0.5}, skill_id=skill, source_id=sid)
    db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 137, "enunciado": STEM + " Observe o gráfico.",
                    "alternativas": ALTS, "gabarito": "B", "imagem_path": "images/2.png"}, skill_id=skill, source_id=sid)
    db.add_item(c, {"area": "MT", "ano": 2023, "numero_questao": 138, "enunciado": STEM,
                    "alternativas": {**ALTS, "C": ""}, "gabarito": "C", "imagem_path": "images/3.png"}, skill_id=skill, source_id=sid)
    c.commit()
    return c


def test_valid_response_is_stored_with_label_metadata_and_unreviewed(conn):
    prov = FakeProvider(good_reply("A"))
    res = generation.generate_for_item(conn, prov, 1, NOW)
    assert res["status"] == "gerada"
    ex = conn.execute("SELECT * FROM explanations WHERE item_id=1").fetchone()
    assert ex["origem"] == "gerada" and ex["modelo"] == "falso:m1" and ex["revisada"] == 0
    assert "Gabarito oficial: A" in ex["trechos_usados"] and ex["gerada_em"].startswith("2026-12-18")
    assert conn.execute("SELECT COUNT(*) FROM alt_explanations WHERE item_id=1").fetchone()[0] == 4
    assert "Gabarito oficial: A" in prov.prompts[0] and "Resolver problemas com porcentagem" in prov.prompts[0]


def test_answer_that_disagrees_with_the_official_key_is_discarded(conn):
    res = generation.generate_for_item(conn, FakeProvider(good_reply("C")), 1, NOW)
    assert res["status"] == "rejeitada" and "gabarito oficial é A" in res["motivo"]
    assert conn.execute("SELECT COUNT(*) FROM explanations").fetchone()[0] == 0


@pytest.mark.parametrize("reply, why", [
    ("sem json nenhum", "JSON"),
    ('{"alternativa_correta": "A"', "JSON"),
    (json.dumps({"sem_base": True}), "base suficiente"),
    (good_reply("A", por_que_correta="curta"), "alternativa correta"),
    (good_reply("A", por_que_erradas={"B": "texto longo o bastante aqui"}), "exatamente"),
    (good_reply("A", por_que_erradas={k: "A alternativa B é a correta, na verdade." if k == "B" else f"Erro comum na {k}, texto." for k in "BCDE"}), "declara correta"),
])
def test_malformed_or_unsafe_responses_are_rejected_and_nothing_is_saved(conn, reply, why):
    res = generation.generate_for_item(conn, FakeProvider(reply), 1, NOW)
    assert res["status"] == "rejeitada" and why in res["motivo"]
    assert conn.execute("SELECT COUNT(*) FROM explanations").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM alt_explanations").fetchone()[0] == 0


def test_questions_that_depend_on_figures_or_lack_alternatives_are_skipped_without_calling_the_model(conn):
    prov = FakeProvider(good_reply("B"))
    r2 = generation.generate_for_item(conn, prov, 2, NOW)
    r3 = generation.generate_for_item(conn, prov, 3, NOW)
    assert r2["status"] == r3["status"] == "pulada" and prov.prompts == []
    assert "figura" in r2["motivo"] and "sem texto" in r3["motivo"]


def test_provider_errors_do_not_stop_the_run_and_existing_items_are_not_regenerated(conn):
    out = generation.run(conn, FakeProvider(ProviderError("HTTP 500")), NOW)
    assert out["contagem"] == {"erro_provedor": 1, "pulada": 2}
    ok = generation.run(conn, FakeProvider(good_reply("A")), NOW)
    assert ok["contagem"]["gerada"] == 1
    again = generation.run(conn, FakeProvider(good_reply("A")), NOW)
    assert again["contagem"].get("gerada") is None and again["contagem"]["ja_existe"] == 1


def test_run_respects_the_limit(conn):
    out = generation.run(conn, FakeProvider("lixo"), NOW, limit=1)
    assert out["contagem"]["rejeitada"] == 1 and sum(out["contagem"].values()) <= 3


def test_level_4_feedback_shows_origin_label_and_only_consults_the_database(conn):
    generation.generate_for_item(conn, FakeProvider(good_reply("A")), 1, NOW)
    s = StudySession(conn, load_thresholds(CONFIG), today=date(2026, 12, 18))
    fb = s.answer(1, "C")
    ex = fb["explicacoes"]
    assert ex["correta"]["alternativa"] == "A" and "gerada por IA (falso:m1)" in ex["correta"]["rotulo"]
    assert "ainda não revisada" in ex["correta"]["rotulo"]
    assert ex["marcada"]["alternativa"] == "C" and "alternativa C" in ex["marcada"]["texto"]
    assert StudySession(conn, load_thresholds(CONFIG), today=date(2026, 12, 18)).answer(2, "A")["explicacoes"] is None


def test_reviewed_label_changes_after_human_review(conn):
    generation.generate_for_item(conn, FakeProvider(good_reply("A")), 1, NOW)
    conn.execute("UPDATE explanations SET revisada=1"); conn.commit()
    s = StudySession(conn, load_thresholds(CONFIG), today=date(2026, 12, 18))
    assert "revisada por uma pessoa" in s.answer(1, "A")["explicacoes"]["correta"]["rotulo"]
