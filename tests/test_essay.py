"""Redação: critérios oficiais, camada sem IA, autoavaliação, IA com salvaguardas e validação."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from tutor import db
from tutor.config import load_thresholds
from tutor.essay import (WARNING, EssayError, ai_review, analyze, combine, copy_analysis, criteria_view,
                         load_criteria, save_essay, self_assess, validate_provider, wrap)
from tutor.ingest.redacao import CriteriaError, LEVELS, build_criteria, parse_levels, read_pdf_pages
from tutor.providers import ConsentRequired, ProviderConfig, build_provider

ROOT = Path(__file__).resolve().parent.parent
CRITERIA = ROOT / "config" / "redacao_criterios.yaml"
CARTILHA = ROOT / "data" / "raw" / "redacao" / "cartilha_2022.pdf"
CFG = load_thresholds(ROOT / "config" / "limiares.yaml").redacao
NOW = datetime(2026, 12, 18, 9, 0, 0)

MOTIVATORS = ("O registro civil de nascimento é o primeiro documento que garante o acesso do cidadão "
              "aos direitos básicos previstos na Constituição brasileira e aos serviços públicos.")


def own_text(lines=12):
    para = ("A desigualdade no acesso a documentos básicos revela falhas históricas na atuação estatal brasileira. "
            "Portanto, medidas coordenadas entre governo e sociedade civil precisam ser implementadas com urgência.")
    return "\n".join([para] * max(1, lines // 3))


# ------------------------------------------------------------- critérios
def test_repo_criteria_file_is_complete_and_cites_its_source():
    c = load_criteria(CRITERIA)
    assert sorted(c.competencias) == [1, 2, 3, 4, 5]
    assert all(sorted(v["niveis"]) == [0, 40, 80, 120, 160, 200] for v in c.competencias.values())
    assert "citada a fonte" in c.fonte["license"] and len(c.fonte["file_hash"]) == 64
    assert "Elabora muito bem proposta de intervenção" in c.competencias[5]["niveis"][200]
    assert "FICA ATENTO" not in json.dumps(c.competencias, ensure_ascii=False)
    view = criteria_view(c)
    assert view["competencias"][0]["niveis"][0]["pontos"] == 200 and view["escala"] == [0, 40, 80, 120, 160, 200]


def test_parser_reads_levels_and_ignores_page_noise_and_warning_boxes():
    page = "\n".join(["1.2  COMPETÊNCIA 2", "200 pontos", "Texto do nível dois cem.", "11", "REDAÇÃO DO ENEM 2022 ", "CARTILHA DO PARTICIPANTE",
                      "continua na página seguinte.", "160 pontos", "Texto cento e sessenta.", "120 pontos", "A", "80 pontos", "B", "40 pontos", "C",
                      "0 ponto", "Zero.", "FICA ATENTO!", "Isto é um aviso.", "1.3  COMPETÊNCIA 3"])
    lv = parse_levels([page])[2]["niveis"]
    assert lv[200] == "Texto do nível dois cem. continua na página seguinte."   # ruído de página removido, texto unido
    assert lv[0] == "Zero." and set(lv) == set(LEVELS)


def test_incomplete_criteria_are_refused():
    with pytest.raises(CriteriaError, match="faltam"):
        build_criteria(["1.1  COMPETÊNCIA 1\n200 pontos\nSó um nível."])


@pytest.mark.skipif(not CARTILHA.exists(), reason="cartilha não baixada (data/raw)")
def test_real_booklet_matches_the_committed_criteria_file():
    fresh = build_criteria(read_pdf_pages(CARTILHA))
    saved = load_criteria(CRITERIA)
    for n in range(1, 6):
        assert {int(k): v for k, v in fresh[str(n)]["niveis"].items()} == saved.competencias[n]["niveis"]
        assert fresh[str(n)]["titulo"] == saved.competencias[n]["titulo"]


# ------------------------------------------------------------ camada 1
def test_line_estimate_follows_paragraphs_and_width():
    assert len(wrap("a b c", 75)) == 1
    assert len(wrap("a b c\n\nd e f", 75)) == 2                       # parágrafo começa linha nova
    assert len(wrap("palavra " * 40, 75)) == 5                        # 40 x 8 caracteres / 75


def test_short_text_gets_the_zero_risk_alert_from_the_cartilha():
    r = analyze("Um texto muito curto.\nDuas linhas.", "", CFG)
    assert r["linhas_total"] <= 7 and any("até 7 linhas" in a for a in r["alertas"])
    assert "estimada" in r["aviso"]
    with pytest.raises(EssayError):
        analyze("   ", "", CFG)


def test_text_with_enough_own_lines_and_no_motivators_has_no_alerts():
    r = analyze(own_text(30), "", CFG)
    assert r["linhas_total"] > 7 and r["alertas"] == [] and r["palavras_copiadas"] == 0


def test_copied_motivator_excerpt_is_detected_and_its_lines_are_discounted():
    essay = own_text(24) + "\n" + MOTIVATORS
    r = analyze(essay, MOTIVATORS, CFG)
    assert r["palavras_copiadas"] >= 20 and r["linhas_com_copia"] >= 1
    assert r["linhas_proprias"] == r["linhas_total"] - r["linhas_com_copia"]
    assert r["trechos_copiados"] and "registro civil" in r["trechos_copiados"][0]
    assert any("não contam para o mínimo" in a for a in r["alertas"])


def test_copy_without_eight_own_lines_raises_the_zero_alert():
    r = analyze(MOTIVATORS + "\n" + MOTIVATORS + "\n" + "Eu concordo com isso.", MOTIVATORS, CFG)
    assert any("pelo menos 8" in a for a in r["alertas"])


def test_similar_words_below_the_threshold_are_not_copy():
    assert copy_analysis("o registro civil de nascimento foi importante", MOTIVATORS, CFG)["palavras_copiadas"] == 0   # só 5 seguidas


def test_copy_detection_ignores_accents_case_and_punctuation():
    r = copy_analysis("O REGISTRO CIVIL, de nascimento: é o primeiro documento que garante.", MOTIVATORS, CFG)
    assert r["palavras_copiadas"] >= 6


# ------------------------------------------------------------ camada 2
def test_self_assessment_sums_levels_and_validates_the_scale():
    r = self_assess({"1": 160, "2": 120, "3": 120, "4": 160, "5": 80})
    assert r["total"] == 640
    with pytest.raises(EssayError, match="fora da escala"):
        self_assess({1: 100, 2: 120, 3: 120, 4: 160, 5: 80})
    with pytest.raises(EssayError, match="cinco"):
        self_assess({1: 120})
    with pytest.raises(EssayError):
        self_assess({1: "a", 2: 0, 3: 0, 4: 0, 5: 0})


# ------------------------------------------------------------ camada 3
class Reader:
    """Provedor falso: devolve uma lista de respostas, uma por chamada."""
    nome, modelo, tipo = "falso", "m1", "local"

    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, **kw):
        self.prompts.append((prompt, kw))
        return self.replies.pop(0)


def reply(notes, quote="Portanto, medidas coordenadas"):
    comp = {str(n): {"nota": notes[n - 1], "justificativa": f"just {n}", "trechos_com_desvios": [quote],
                     "pontos_fortes": "bom", "dicas": "dica"} for n in range(1, 6)}
    return json.dumps({"competencias": comp}, ensure_ascii=False)


@pytest.fixture()
def conn():
    c = db.connect(":memory:"); db.init_db(c)
    return c


@pytest.fixture()
def criteria():
    return load_criteria(CRITERIA)


def validate(conn, name="falso"):
    conn.execute("INSERT INTO providers (nome, tipo, modelo, validado_redacao) VALUES (?,?,?,1)", (name, "local", "m1"))
    conn.commit()


def test_unvalidated_provider_gives_feedback_but_no_grade(conn, criteria):
    prov = Reader([reply([160] * 5), reply([160] * 5)])
    out = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)
    assert out["nota"] is None and out["validado"] is False and "sem nota" in out["aviso_validacao"]
    assert out["aviso"] == WARNING and out["feedback"][1]["dicas"] == ["dica", "dica"]


def test_validated_provider_releases_the_mean_of_two_independent_readings(conn, criteria):
    validate(conn)
    prov = Reader([reply([160, 120, 120, 160, 80]), reply([120, 120, 160, 160, 120])])
    out = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)
    n = out["nota"]
    assert n["competencias"] == {1: 140, 2: 120, 3: 140, 4: 160, 5: 100} and n["total"] == 660
    assert n["totais_das_leituras"] == [640, 680] and n["confianca"] == "normal" and "faixa" not in n
    assert out["aviso"] == WARNING
    p1, p2 = prov.prompts[0][0], prov.prompts[1][0]
    assert "avaliador 1" in p1 and "avaliador 2" in p2
    assert "just " not in p2 and "160" in p1 and "Elabora muito bem proposta de intervenção" in p1   # critérios oficiais no prompt
    assert len(prov.prompts) == 2


def test_divergent_readings_show_a_range_and_low_confidence(conn, criteria):
    validate(conn)
    prov = Reader([reply([200] * 5), reply([120, 200, 200, 200, 200])])            # 80 de diferença em C1... total 1000 vs 920
    near = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)["nota"]
    assert near["confianca"] == "normal"
    prov = Reader([reply([200] * 5), reply([80, 200, 200, 200, 200])])             # 120 em C1 e 120 no total
    far = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)["nota"]
    assert far["confianca"] == "baixa" and far["faixa"] == [880, 1000] and "faixa" in far["aviso_divergencia"]


def test_divergence_rule_matches_the_cartilha_thresholds():
    def reading(**over):
        return {n: {"nota": over.get(f"c{n}", 120)} for n in range(1, 6)}
    base = reading()
    assert combine([base, reading(c1=200)], CFG)["divergente"] is False     # 80 em uma competência: ainda aceito
    assert combine([base, reading(c1=40)], CFG)["divergente"] is False
    assert combine([reading(c1=200), reading(c1=80)], CFG)["divergente"] is True   # 120 em uma competência
    assert combine([base, reading(c1=160, c2=160, c3=160)], CFG)["divergente"] is True   # 120 no total, nenhuma passa de 40
    assert combine([base, reading(c1=160, c2=160)], CFG)["divergente"] is False         # 80 no total


def test_quotes_that_are_not_in_the_text_are_dropped(conn, criteria):
    prov = Reader([reply([120] * 5, quote="frase que não existe no texto"), reply([120] * 5)])
    out = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)
    assert out["feedback"][1]["trechos_com_desvios"][0] == [] and out["feedback"][1]["trechos_com_desvios"][1] == ["Portanto, medidas coordenadas"]


@pytest.mark.parametrize("bad", ["sem json", json.dumps({"competencias": {}}),
                                 reply([100, 120, 120, 120, 120]), reply([120, 120, 120, 120, 999])])
def test_malformed_or_out_of_scale_readings_are_errors_not_guesses(conn, criteria, bad):
    with pytest.raises(EssayError):
        ai_review(conn, Reader([bad, bad]), criteria, own_text(), "", CFG, consent=False)


def test_api_provider_needs_consent_before_any_text_leaves(conn, criteria):
    sent = []
    cfg = ProviderConfig("api1", "api", "openai", "https://x.test/v1", "m", "K")
    prov = build_provider(cfg, env={"K": "segredo"}, enabled=True,
                          transport=lambda url, h, b, t: sent.append(b) or {"choices": [{"message": {"content": reply([120] * 5)}}]})
    with pytest.raises(ConsentRequired):
        ai_review(conn, prov, criteria, own_text(), "", CFG, consent=False)
    assert sent == []
    out = ai_review(conn, prov, criteria, own_text(), "", CFG, consent=True)
    assert len(sent) == 2 and out["leituras"] == 2


# ---------------------------------------------------------------- validação
def dataset(totals):
    return [{"texto": own_text(), "notas": {str(n): t for n in range(1, 6)}} for t in totals]


def test_validation_approves_a_provider_that_matches_official_grades(conn, criteria):
    data = dataset([200, 160, 120, 160, 200, 120, 160, 200, 120, 160])
    prov = Reader(sum(([reply([d["notas"]["1"]] * 5)] * 2 for d in data), []))
    res = validate_provider(conn, prov, criteria, data, CFG, consent=False)
    assert res["aprovado"] and res["erro_medio_absoluto_total"] == 0.0
    assert conn.execute("SELECT validado_redacao FROM providers WHERE nome='falso'").fetchone()[0] == 1


def test_validation_refuses_a_generous_provider_few_essays_or_only_perfect_scores(conn, criteria):
    data = dataset([120, 80, 160, 40, 120, 80, 160, 120, 80, 160])
    generous = Reader([reply([200] * 5)] * 20)                          # dá 200 para tudo
    res = validate_provider(conn, generous, criteria, data, CFG, consent=False)
    assert not res["aprovado"] and any("acima de 40" in p for p in res["problemas"]) and max(res["vies_por_competencia"].values()) > 40
    assert conn.execute("SELECT validado_redacao FROM providers WHERE nome='falso'").fetchone()[0] == 0

    few = validate_provider(conn, Reader([reply([200] * 5)] * 6), criteria, dataset([200, 200, 200]), CFG, consent=False)
    assert not few["aprovado"] and any("pelo menos 10" in p for p in few["problemas"])
    perfect = validate_provider(conn, Reader([reply([200] * 5)] * 20), criteria, dataset([200] * 10), CFG, consent=False)
    assert not perfect["aprovado"] and any("notas totais diferentes" in p for p in perfect["problemas"])


# ------------------------------------------------------------- persistência
def test_save_essay_stores_layers_and_never_a_key(conn):
    eid = save_essay(conn, "texto", NOW, lines=12, copy_detected=False,
                     self_assessment={"competencias": {1: 120}, "total": 120})
    row = conn.execute("SELECT * FROM essays WHERE id=?", (eid,)).fetchone()
    assert row["linhas"] == 12 and row["copia_detectada"] == 0 and json.loads(row["autoavaliacao"])["total"] == 120
    assert row["nota_ia"] is None and row["provedor"] is None
