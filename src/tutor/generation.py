"""Geração de explicações na montagem (nunca em tempo real) e verificação contra o gabarito.

Para cada questão, pede-se ao provedor: por que a alternativa certa está certa e por que cada
errada está errada. Nada entra no banco sem passar por todas as verificações:
1. a questão tem texto suficiente (alternativas e enunciado em texto, sem depender de figura);
2. a resposta é um JSON no formato pedido;
3. a alternativa que o modelo diz ser a correta é a do GABARITO OFICIAL (senão, descarta);
4. há texto para as quatro alternativas erradas, e nenhuma delas é declarada correta.
O que passa grava `origem='gerada'`, com modelo, data, trechos usados e `revisada=0`.
A interface mostra o rótulo de origem. O envio ao provedor só leva texto de prova, nunca dado do aluno.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime

from tutor import db
from tutor.providers import Provider, ProviderError

LETTERS = "ABCDE"
AREA_PROFESSOR = {"MT": "Matemática", "CN": "Ciências da Natureza (Física, Química e Biologia)",
                  "CH": "Ciências Humanas (História, Geografia, Filosofia e Sociologia)",
                  "LC": "Linguagens, Códigos e suas Tecnologias (Língua Portuguesa, literatura, artes e língua estrangeira)"}


def system_for(area: str | None) -> str:
    """Instrução de sistema pela área da questão (Matemática se a área for desconhecida)."""
    return (f"Você é um professor de {AREA_PROFESSOR.get(area or 'MT', 'Matemática')} do ensino médio. Explique em português do Brasil, "
            "de forma curta e correta. Use SOMENTE o enunciado, as alternativas, o gabarito oficial e a "
            "habilidade informados. Responda apenas com JSON.")


SYSTEM = system_for("MT")
_FIGURE = re.compile(r"(?i)\b(figura|gr[aá]fico|tabela|imagem|mapa|esquema|planta|ilustra)")
_MIN_STEM = 60


def build_prompt(stem: str, alts: dict[str, str], gabarito: str, skill: str) -> str:
    wrong = [x for x in LETTERS if x != gabarito]
    alt_txt = "\n".join(f"{k}) {alts[k]}" for k in LETTERS)
    return (
        f"Habilidade da Matriz de Referência do Enem: {skill}\n\nEnunciado:\n{stem}\n\n"
        f"Alternativas:\n{alt_txt}\n\nGabarito oficial: {gabarito}\n\n"
        "Responda com um JSON neste formato exato:\n"
        '{"alternativa_correta": "<letra>", "por_que_correta": "<passo a passo curto>", '
        '"por_que_erradas": {' + ", ".join(f'"{x}": "<erro provável que leva a esta alternativa>"' for x in wrong) + "}}\n"
        'Se faltar informação no texto (por exemplo, depende de uma figura), responda {"sem_base": true}.'
    )


def usable_text(stem: str, alts: dict[str, str]) -> str | None:
    """None se o texto basta; senão, o motivo de pular."""
    if len(stem.strip()) < _MIN_STEM:
        return "enunciado curto demais em texto"
    if any(not (alts.get(k) or "").strip() for k in LETTERS):
        return "alternativas sem texto (figura ou não extraídas)"
    if _FIGURE.search(stem):
        return "o enunciado depende de figura, gráfico ou tabela"
    return None


def parse_response(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("a resposta não contém JSON")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON inválido: {e.msg}") from None


def verify(parsed: dict, gabarito: str) -> list[str]:
    """Lista de problemas; vazia = aprovado."""
    if parsed.get("sem_base"):
        return ["o modelo disse não ter base suficiente"]
    errs = []
    if parsed.get("alternativa_correta") != gabarito:
        errs.append(f"o modelo apontou {parsed.get('alternativa_correta')!r}; o gabarito oficial é {gabarito}")
    good = parsed.get("por_que_correta")
    if not isinstance(good, str) or len(good.strip()) < 20:
        errs.append("falta a explicação da alternativa correta")
    wrong = parsed.get("por_que_erradas")
    expected = [x for x in LETTERS if x != gabarito]
    if not isinstance(wrong, dict) or sorted(wrong) != expected:
        errs.append(f"as erradas devem ser exatamente {expected}")
    else:
        for k in expected:
            t = wrong[k]
            if not isinstance(t, str) or len(t.strip()) < 10:
                errs.append(f"falta explicação da alternativa {k}")
            elif re.search(rf"(?i)alternativa\s+{k}\s+(é|esta|está)\s+(a\s+)?(correta|certa)", t):
                errs.append(f"a explicação da errada {k} a declara correta")
    return errs


def label(modelo: str | None, revisada: int) -> str:
    return (f"Explicação gerada por IA ({modelo}) a partir do gabarito oficial e verificada contra ele; "
            + ("revisada por uma pessoa." if revisada else "ainda não revisada por uma pessoa."))


def generate_for_item(conn: sqlite3.Connection, provider: Provider, item_id: int,
                      now: datetime) -> dict:
    it = conn.execute(
        "SELECT i.*, s.descricao AS hab, s.codigo FROM items i JOIN skills s ON s.id=i.skill_id WHERE i.id=?",
        (item_id,)).fetchone()
    if it is None:
        raise ValueError(f"questão inexistente: {item_id}")
    if conn.execute("SELECT 1 FROM explanations WHERE item_id=? AND origem='gerada'", (item_id,)).fetchone():
        return {"item_id": item_id, "status": "ja_existe"}
    alts = json.loads(it["alternativas"])
    why = usable_text(it["enunciado"], alts)
    if why:
        return {"item_id": item_id, "status": "pulada", "motivo": why}
    prompt = build_prompt(it["enunciado"], alts, it["gabarito"], f"{it['codigo']}: {it['hab']}")
    try:
        raw = provider.generate(prompt, system=system_for(it["area"]), max_tokens=1500)
        parsed = parse_response(raw)
    except ProviderError as e:
        return {"item_id": item_id, "status": "erro_provedor", "motivo": str(e)}
    except ValueError as e:
        return {"item_id": item_id, "status": "rejeitada", "motivo": str(e)}
    errs = verify(parsed, it["gabarito"])
    if errs:
        return {"item_id": item_id, "status": "rejeitada", "motivo": "; ".join(errs)}
    meta = {"model": f"{provider.nome}:{provider.modelo}", "generated_at": now.date().isoformat(),
            "snippets_used": [f"Habilidade {it['codigo']}: {it['hab']}",
                              f"Gabarito oficial: {it['gabarito']}",
                              f"Enunciado (sha256): {hashlib.sha256(it['enunciado'].encode()).hexdigest()}"],
            "reviewed": False}
    try:
        db.add_explanation(conn, texto=parsed["por_que_correta"].strip(), origem="gerada",
                           source_id=it["source_id"], item_id=item_id, generated=meta)
        for k, text in parsed["por_que_erradas"].items():
            db.add_alt_explanation(conn, item_id=item_id, alternativa=k, texto=text.strip(),
                                   origem="gerada", source_id=it["source_id"], generated=meta)
    except Exception:
        conn.rollback()
        raise
    return {"item_id": item_id, "status": "gerada"}


def run(conn: sqlite3.Connection, provider: Provider, now: datetime, limit: int | None = None,
        item_ids: list[int] | None = None, areas: list[str] | None = None) -> dict:
    if item_ids:
        ids = item_ids
    elif areas:
        marks = ",".join("?" for _ in areas)
        ids = [r[0] for r in conn.execute(f"SELECT id FROM items WHERE area IN ({marks}) ORDER BY ano DESC, numero_questao", areas)]
    else:
        ids = [r[0] for r in conn.execute("SELECT id FROM items ORDER BY ano DESC, numero_questao")]
    counts: dict[str, int] = {}
    details = []
    tried = 0
    seguidos = 0                                   # erros seguidos do provedor (chave errada, sem saldo, fora do ar)
    for i in ids:
        res = generate_for_item(conn, provider, i, now)
        counts[res["status"]] = counts.get(res["status"], 0) + 1
        details.append(res)
        seguidos = seguidos + 1 if res["status"] == "erro_provedor" else 0
        if seguidos >= 3:                          # não insiste em centenas de pedidos que vão falhar do mesmo jeito
            counts["interrompido_por_erros_do_provedor"] = 1
            break
        if res["status"] in ("gerada", "rejeitada", "erro_provedor"):
            tried += 1
        if limit is not None and tried >= limit:
            break
    return {"contagem": counts, "detalhes": details}


def explanations_for_feedback(conn: sqlite3.Connection, item_id: int, marked: str, correct: str) -> dict | None:
    """Nível 4 do feedback: consulta ao que foi gerado na montagem. Nada é gerado aqui."""
    good = conn.execute("SELECT texto, modelo, revisada FROM explanations WHERE item_id=? AND origem='gerada'",
                        (item_id,)).fetchone()
    if good is None:
        return None
    out = {"correta": {"alternativa": correct, "texto": good["texto"], "rotulo": label(good["modelo"], good["revisada"])}}
    if marked != correct:
        bad = conn.execute("SELECT texto, modelo, revisada FROM alt_explanations WHERE item_id=? AND alternativa=?"
                           " AND origem='gerada'", (item_id, marked)).fetchone()
        if bad:
            out["marcada"] = {"alternativa": marked, "texto": bad["texto"], "rotulo": label(bad["modelo"], bad["revisada"])}
    return out
