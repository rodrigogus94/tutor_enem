"""Redação: três camadas, da mais segura para a mais opcional.

1. Sem IA: contagem estimada de linhas e detecção de cópia dos textos motivadores, com os
   alertas de nota zero da Cartilha do Participante (até 7 linhas; cópia sem 8 linhas próprias).
2. Autoavaliação: o aluno escolhe o nível de cada competência lendo os critérios oficiais.
3. IA opcional (provedor): duas leituras independentes, cada uma com os critérios oficiais no
   prompt; nota final = média; se as leituras divergirem (mais de 100 pontos no total ou mais
   de 80 em uma competência, como na banca), mostra faixa e avisa confiança baixa.

Salvaguardas: a nota da IA só aparece para provedor validado contra redações com nota oficial;
o aviso "não é a nota do Inep" é fixo; com API, o texto só sai com consentimento explícito;
trechos citados pela IA que não existem no texto são descartados.
"""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from tutor.config import RedacaoCfg
from tutor.ingest.validator import ensure_valid_source
from tutor.providers import Provider

SCALE = (0, 40, 80, 120, 160, 200)
COMPETENCIES = (1, 2, 3, 4, 5)
WARNING = "Nota estimada por IA, não é a nota do Inep; leve a redação a um professor."


class EssayError(ValueError):
    pass


# ---------------------------------------------------------------- critérios
@dataclass(frozen=True)
class Criteria:
    fonte: dict
    competencias: dict[int, dict]     # {1: {"titulo", "pagina_pdf", "niveis": {200: texto, ...}}}


def load_criteria(path: str | Path) -> Criteria:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    ensure_valid_source(data.get("fonte") or {})
    comps: dict[int, dict] = {}
    for key, raw in (data.get("competencias") or {}).items():
        levels = {int(k): v for k, v in raw["niveis"].items()}
        if sorted(levels) != sorted(SCALE) or not all(str(v).strip() for v in levels.values()):
            raise EssayError(f"competência {key}: faltam níveis oficiais")
        comps[int(key)] = {"titulo": raw["titulo"], "pagina_pdf": raw.get("pagina_pdf"), "niveis": levels}
    if sorted(comps) != list(COMPETENCIES):
        raise EssayError("os critérios precisam das competências 1 a 5")
    return Criteria(data["fonte"], comps)


def criteria_view(c: Criteria) -> dict:
    return {"fonte": c.fonte, "escala": list(SCALE), "competencias": [
        {"numero": n, "titulo": v["titulo"],
         "niveis": [{"pontos": p, "texto": v["niveis"][p]} for p in sorted(v["niveis"], reverse=True)]}
        for n, v in sorted(c.competencias.items())]}


# ------------------------------------------------------- camada 1: sem IA
def _norm_word(w: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")


def _words(text: str) -> list[str]:
    return [_norm_word(w) for w in re.findall(r"\w+", text)]


def wrap(text: str, chars_per_line: int) -> list[list[tuple[int, str]]]:
    """Quebra o texto em linhas de até `chars_per_line` caracteres (parágrafo começa linha nova).
    Devolve, por linha, as palavras com o índice (na ordem de `_words`)."""
    lines: list[list[tuple[int, str]]] = []
    idx = 0
    for para in [p for p in re.split(r"\n+", text.strip()) if p.strip()]:
        cur: list[tuple[int, str]] = []
        size = 0
        for w in para.split():
            n_inner = len(re.findall(r"\w+", w)) or 0
            if cur and size + 1 + len(w) > chars_per_line:
                lines.append(cur)
                cur, size = [], 0
            cur.append((idx, w))
            size += len(w) + (1 if size else 0)
            idx += n_inner
        if cur:
            lines.append(cur)
    return lines


def count_lines(text: str, cfg: RedacaoCfg) -> int:
    return len(wrap(text, cfg.caracteres_por_linha))


def copy_analysis(text: str, motivators: str, cfg: RedacaoCfg) -> dict:
    """Marca como cópia toda sequência de `copia_palavras_seguidas` palavras (ou mais) que também
    aparece nos textos motivadores. Linha com cópia, inteira ou em parte, não conta (Cartilha)."""
    n = cfg.copia_palavras_seguidas
    essay, mot = _words(text), _words(motivators or "")
    grams = {tuple(mot[i:i + n]) for i in range(len(mot) - n + 1)} if len(mot) >= n else set()
    copied = [False] * len(essay)
    for i in range(len(essay) - n + 1):
        if tuple(essay[i:i + n]) in grams:
            for j in range(i, i + n):
                copied[j] = True
    lines = wrap(text, cfg.caracteres_por_linha)
    copy_lines = [k for k, ln in enumerate(lines) if any(copied[i] for i, _ in ln if i < len(copied))]
    excerpts, run = [], []
    for i, c in enumerate(copied):
        if c:
            run.append(i)
        elif run:
            excerpts.append(run); run = []
    if run:
        excerpts.append(run)
    raw_words = re.findall(r"\w+", text)
    return {
        "palavras": len(essay), "palavras_copiadas": sum(copied),
        "parcela_copiada": round(sum(copied) / len(essay), 3) if essay else 0.0,
        "linhas_total": len(lines), "linhas_com_copia": len(copy_lines),
        "linhas_proprias": len(lines) - len(copy_lines),
        "trechos_copiados": [" ".join(raw_words[r[0]:r[-1] + 1]) for r in excerpts][:10],
    }


def analyze(text: str, motivators: str, cfg: RedacaoCfg) -> dict:
    """Camada 1. Estimativa: o número real de linhas só se conhece na folha manuscrita."""
    if not text.strip():
        raise EssayError("escreva o texto da redação")
    cp = copy_analysis(text, motivators, cfg)
    alerts = []
    if cp["linhas_total"] <= cfg.linhas_zero_ate:
        alerts.append(f"Risco de nota zero: a Cartilha do Inep zera redação de até {cfg.linhas_zero_ate} linhas manuscritas "
                      f"(estimativa deste texto: {cp['linhas_total']}).")
    if cp["linhas_com_copia"] and cp["linhas_proprias"] < cfg.linhas_proprias_minimas:
        alerts.append(f"Risco de nota zero: há cópia dos textos motivadores sem pelo menos {cfg.linhas_proprias_minimas} "
                      f"linhas de produção própria (estimativa: {cp['linhas_proprias']}).")
    elif cp["linhas_com_copia"]:
        alerts.append(f"{cp['linhas_com_copia']} linha(s) com trechos copiados dos textos motivadores não contam para o "
                      "mínimo de linhas, e a Competência 2 não admite nota alta com cópia.")
    return {**cp, "alertas": alerts,
            "aviso": f"Contagem estimada em ~{cfg.caracteres_por_linha} caracteres por linha manuscrita; "
                     "confira na folha de redação. A detecção de cópia só enxerga os textos motivadores que você colar."}


# ------------------------------------------------------- camada 2: autoavaliação
def self_assess(levels: dict) -> dict:
    """`levels`: {1..5: pontos}. Devolve as notas e o total (máximo 1.000)."""
    try:
        notes = {int(k): int(v) for k, v in levels.items()}
    except (TypeError, ValueError):
        raise EssayError("os níveis devem ser números") from None
    if sorted(notes) != list(COMPETENCIES):
        raise EssayError("informe o nível das cinco competências")
    bad = {k: v for k, v in notes.items() if v not in SCALE}
    if bad:
        raise EssayError(f"níveis fora da escala {list(SCALE)}: {bad}")
    return {"competencias": notes, "total": sum(notes.values())}


# ------------------------------------------------------- camada 3: IA opcional
SYSTEM = ("Você é um avaliador de redações do Enem. Avalie SOMENTE com os critérios oficiais fornecidos, "
          "sem inventar critérios. Seja específico e cite trechos literais do texto. Responda apenas com JSON.")


def build_prompt(criteria: Criteria, text: str, motivators: str, reader: int) -> str:
    crit = []
    for n, v in sorted(criteria.competencias.items()):
        crit.append(f"Competência {n}: {v['titulo']}")
        crit += [f"  {p} pontos: {v['niveis'][p]}" for p in sorted(v["niveis"], reverse=True)]
    mot = f"\n\nTextos motivadores (não conte como produção própria o que for copiado deles):\n{motivators}" if motivators.strip() else ""
    return (
        f"Você é o avaliador {reader}. Avalie de forma independente, como se ninguém mais fosse ler.\n\n"
        f"Critérios oficiais (Inep, escala 0, 40, 80, 120, 160 ou 200 por competência):\n" + "\n".join(crit) + mot +
        f"\n\nRedação:\n{text}\n\n"
        'Responda com JSON: {"competencias": {"1": {"nota": <0|40|80|120|160|200>, "justificativa": "...", '
        '"trechos_com_desvios": ["<trecho literal>"], "pontos_fortes": "...", "dicas": "..."}, "2": {...}, ..., "5": {...}}}')


def parse_reading(raw: str, text: str) -> dict:
    s, e = raw.find("{"), raw.rfind("}")
    if s < 0 or e <= s:
        raise EssayError("a resposta do modelo não contém JSON")
    try:
        data = json.loads(raw[s:e + 1])["competencias"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise EssayError("JSON fora do formato esperado") from None
    flat = re.sub(r"\s+", " ", text)
    out = {}
    for n in COMPETENCIES:
        c = data.get(str(n))
        if not isinstance(c, dict) or c.get("nota") not in SCALE or isinstance(c.get("nota"), bool):
            raise EssayError(f"competência {n}: nota ausente ou fora da escala")
        quotes = [q for q in (c.get("trechos_com_desvios") or []) if isinstance(q, str) and q.strip()
                  and re.sub(r"\s+", " ", q).strip() in flat]          # descarta citação inventada
        out[n] = {"nota": c["nota"], "justificativa": str(c.get("justificativa", "")).strip(),
                  "trechos_com_desvios": quotes, "pontos_fortes": str(c.get("pontos_fortes", "")).strip(),
                  "dicas": str(c.get("dicas", "")).strip()}
    return out


def combine(readings: list[dict], cfg: RedacaoCfg) -> dict:
    a, b = readings
    comp = {n: (a[n]["nota"] + b[n]["nota"]) / 2 for n in COMPETENCIES}
    tot_a, tot_b = sum(a[n]["nota"] for n in COMPETENCIES), sum(b[n]["nota"] for n in COMPETENCIES)
    divergent = (abs(tot_a - tot_b) > cfg.divergencia_total
                 or any(abs(a[n]["nota"] - b[n]["nota"]) > cfg.divergencia_competencia for n in COMPETENCIES))
    result = {"competencias": comp, "total": (tot_a + tot_b) / 2, "totais_das_leituras": [tot_a, tot_b],
              "divergente": divergent, "confianca": "baixa" if divergent else "normal"}
    if divergent:
        result["faixa"] = [min(tot_a, tot_b), max(tot_a, tot_b)]
        result["aviso_divergencia"] = ("As duas leituras divergiram mais do que a banca aceita (mais de "
                                       f"{cfg.divergencia_total} pontos no total ou {cfg.divergencia_competencia} em uma competência): "
                                       "mostro uma faixa, com confiança baixa.")
    return result


def provider_validated(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute("SELECT validado_redacao FROM providers WHERE nome=?", (name,)).fetchone()
    return bool(row and row["validado_redacao"])


def ai_review(conn: sqlite3.Connection, provider: Provider, criteria: Criteria, text: str, motivators: str,
              cfg: RedacaoCfg, *, consent: bool) -> dict:
    """Duas leituras independentes. Sem provedor validado, devolve só o feedback (sem notas)."""
    if not text.strip():
        raise EssayError("escreva o texto da redação")
    readings = []
    for reader in (1, 2):
        raw = provider.generate(build_prompt(criteria, text, motivators, reader), system=SYSTEM,
                                max_tokens=3000, student_text=True, consent=consent)
        readings.append(parse_reading(raw, text))
    validated = provider_validated(conn, provider.nome)
    combined = combine(readings, cfg)
    feedback = {n: {k: [r[n][k] for r in readings] for k in ("justificativa", "trechos_com_desvios", "pontos_fortes", "dicas")}
                for n in COMPETENCIES}
    out = {"aviso": WARNING, "provedor": f"{provider.nome}:{provider.modelo}", "validado": validated,
           "feedback": feedback, "leituras": 2}
    if validated:
        out["nota"] = combined
    else:
        out["nota"] = None
        out["aviso_validacao"] = ("Este provedor ainda não foi validado contra redações com nota oficial; "
                                  "mostro só o feedback, sem nota.")
    return out


# ----------------------------------------------------------- validação do provedor
def validate_provider(conn: sqlite3.Connection, provider: Provider, criteria: Criteria,
                      dataset: list[dict], cfg: RedacaoCfg, *, consent: bool) -> dict:
    """Mede a diferença entre a nota da IA e a nota oficial. `dataset`: [{"texto", "notas": {1..5}}].
    Só marca `validado_redacao=1` se houver redações suficientes, notas variadas e erro dentro do limite."""
    dataset = [{**d, "notas": {int(k): int(v) for k, v in d["notas"].items()}} for d in dataset]
    totals = {sum(d["notas"].values()) for d in dataset}
    problems = []
    if len(dataset) < cfg.validacao_minimo_redacoes:
        problems.append(f"são necessárias pelo menos {cfg.validacao_minimo_redacoes} redações (há {len(dataset)})")
    if len(totals) < cfg.validacao_totais_distintos:
        problems.append(f"o conjunto precisa de pelo menos {cfg.validacao_totais_distintos} notas totais diferentes "
                        "(só redações nota 1.000 não detectam um avaliador generoso demais)")
    errs: dict[int, list[float]] = {n: [] for n in COMPETENCIES}
    tot_err = []
    for d in dataset:
        readings = []
        for reader in (1, 2):
            raw = provider.generate(build_prompt(criteria, d["texto"], d.get("motivadores", ""), reader),
                                    system=SYSTEM, max_tokens=3000, student_text=True, consent=consent)
            readings.append(parse_reading(raw, d["texto"]))
        comb = combine(readings, cfg)
        for n in COMPETENCIES:
            errs[n].append(comb["competencias"][n] - d["notas"][n])
        tot_err.append(comb["total"] - sum(d["notas"].values()))
    mae = {n: round(sum(abs(e) for e in v) / len(v), 1) for n, v in errs.items()} if dataset else {}
    bias = {n: round(sum(v) / len(v), 1) for n, v in errs.items()} if dataset else {}
    if mae and max(mae.values()) > cfg.validacao_erro_maximo:
        problems.append(f"erro médio por competência acima de {cfg.validacao_erro_maximo:.0f} pontos: {mae}")
    approved = not problems
    conn.execute(
        "INSERT INTO providers (nome, tipo, modelo, validado_redacao) VALUES (?,?,?,?)"
        " ON CONFLICT(nome) DO UPDATE SET validado_redacao=excluded.validado_redacao, modelo=excluded.modelo",
        (provider.nome, provider.tipo, provider.modelo, int(approved)))
    conn.commit()
    return {"aprovado": approved, "redacoes": len(dataset), "erro_medio_absoluto_por_competencia": mae,
            "vies_por_competencia": bias,
            "erro_medio_absoluto_total": round(sum(abs(e) for e in tot_err) / len(tot_err), 1) if tot_err else None,
            "problemas": problems}


# ------------------------------------------------------------------ persistência
def save_essay(conn: sqlite3.Connection, text: str, now: datetime, *, lines: int | None = None,
               copy_detected: bool | None = None, self_assessment: dict | None = None,
               ai: dict | None = None) -> int:
    nota_ia = json.dumps(ai["nota"], ensure_ascii=False) if ai and ai.get("nota") else None
    faixa = json.dumps(ai["nota"]["faixa"]) if ai and ai.get("nota") and ai["nota"].get("faixa") else None
    cur = conn.execute(
        "INSERT INTO essays (texto, linhas, copia_detectada, autoavaliacao, nota_ia, faixa, provedor, leituras, criado_em)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (text, lines, None if copy_detected is None else int(copy_detected),
         json.dumps(self_assessment, ensure_ascii=False) if self_assessment else None, nota_ia, faixa,
         ai["provedor"] if ai else None, json.dumps(ai["feedback"], ensure_ascii=False) if ai else None,
         now.isoformat(timespec="seconds")))
    conn.commit()
    return int(cur.lastrowid)


__all__ = ["Criteria", "load_criteria", "criteria_view", "analyze", "self_assess", "ai_review", "combine",
           "validate_provider", "save_essay", "provider_validated", "EssayError", "WARNING"]
