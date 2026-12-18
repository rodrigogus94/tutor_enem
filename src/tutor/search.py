"""Busca nas fontes por palavras (SQLite FTS5), 100% local e sem modelo de linguagem.

Indexa: habilidades da Matriz, explicações (com o rótulo de origem) e o texto das questões.
Toda resposta traz a fonte (documento, local, ano, licença). Se nada nas fontes cobre a
pergunta, a resposta é "sem base" em vez de um palpite: pelo menos 60% das palavras
relevantes da pergunta precisa aparecer no trecho devolvido.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata

STOPWORDS = frozenset("""a o as os um uma uns umas de do da dos das em no na nos nas por para com sem sobre
e ou que qual quais como quando onde porque por que se ao aos à às é são ser foi eu me meu minha seu sua
mais menos muito pouco isso isto esse essa aquele aquela entre até então já não sim""".split())
SNIPPET = 220


def _norm(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def tokens(query: str) -> list[str]:
    out, seen = [], set()
    for t in re.findall(r"\w+", _norm(query)):
        if t not in STOPWORDS and len(t) > 1 and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def stem(token: str) -> str:
    """Radical aproximado (sem lematizador): os 6 primeiros caracteres das palavras longas,
    para que "geometria" encontre "geométricos". É só um prefixo; a checagem de cobertura usa o mesmo."""
    return token[:6] if len(token) > 6 else token


def _expected(conn: sqlite3.Connection) -> int:
    n = conn.execute("SELECT (SELECT COUNT(*) FROM skills) + (SELECT COUNT(*) FROM explanations)"
                     " + (SELECT COUNT(*) FROM items)").fetchone()[0]
    return n


def build_index(conn: sqlite3.Connection) -> int:
    conn.execute("DROP TABLE IF EXISTS search_fts")
    conn.execute("CREATE VIRTUAL TABLE search_fts USING fts5("
                 "texto, titulo, tipo UNINDEXED, ref UNINDEXED, fonte_id UNINDEXED, rotulo UNINDEXED,"
                 " tokenize='unicode61 remove_diacritics 2')")
    conn.execute(
        "INSERT INTO search_fts SELECT descricao, 'Habilidade ' || area || '-' || codigo, 'habilidade', id,"
        " source_id, 'Texto da Matriz de Referência' FROM skills")
    conn.execute(
        "INSERT INTO search_fts SELECT e.texto, 'Explicação', 'explicacao', e.id, e.source_id,"
        " CASE e.origem WHEN 'gerada' THEN 'Gerada por IA' || CASE e.revisada WHEN 1 THEN ' (revisada)' ELSE ' (não revisada)' END"
        " WHEN 'autoral' THEN 'Texto autoral' ELSE 'Trecho citado' END FROM explanations e")
    conn.execute(
        "INSERT INTO search_fts SELECT enunciado, 'Questão ' || ano || ' nº ' || numero_questao, 'questao', id,"
        " source_id, 'Prova oficial do Inep' FROM items")
    conn.execute("CREATE TABLE IF NOT EXISTS search_meta (n INTEGER)")
    conn.execute("DELETE FROM search_meta")
    conn.execute("INSERT INTO search_meta VALUES (?)", (_expected(conn),))
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM search_fts").fetchone()[0]


def ensure_index(conn: sqlite3.Connection) -> None:
    try:
        n = conn.execute("SELECT n FROM search_meta").fetchone()
        if n is not None and n[0] == _expected(conn):
            return
    except sqlite3.OperationalError:
        pass
    build_index(conn)


def _snippet(text: str, toks: list[str]) -> str:
    flat = re.sub(r"\s+", " ", text).strip()
    low = _norm(flat)
    pos = min((low.find(t) for t in toks if low.find(t) >= 0), default=0)
    start = max(0, pos - 60)
    piece = flat[start:start + SNIPPET]
    return ("… " if start else "") + piece + (" …" if start + SNIPPET < len(flat) else "")


def search(conn: sqlite3.Connection, query: str, limit: int = 5, include_questions: bool = True) -> dict:
    toks = tokens(query)
    if not toks:
        return {"resultados": [], "mensagem": "Escreva algumas palavras sobre o que quer encontrar."}
    ensure_index(conn)
    stems = [stem(t) for t in toks]
    fts_q = " OR ".join(f'"{t}"*' for t in stems)
    need = max(1, -(-6 * len(toks) // 10))                 # pelo menos 60% das palavras
    out = []
    for r in conn.execute(
        "SELECT texto, titulo, tipo, ref, fonte_id, rotulo, bm25(search_fts) AS rank FROM search_fts"
        " WHERE search_fts MATCH ? AND (? OR tipo <> 'questao') ORDER BY rank LIMIT 60", (fts_q, int(include_questions))):
        low = _norm(r["texto"] + " " + r["titulo"])
        words = set(re.findall(r"\w+", low))
        hit = sum(1 for t in stems if any(w.startswith(t) for w in words))
        if hit < need:
            continue
        src = conn.execute("SELECT document, locator, year, license, accessed_at FROM sources WHERE id=?",
                           (r["fonte_id"],)).fetchone()
        out.append({"tipo": r["tipo"], "ref": r["ref"], "titulo": r["titulo"], "rotulo": r["rotulo"],
                    "trecho": _snippet(r["texto"], toks), "palavras_encontradas": hit,
                    "fonte": dict(src) if src else None})
    out.sort(key=lambda x: -x["palavras_encontradas"])
    out = out[:limit]
    if not out:
        return {"resultados": [], "mensagem": "Não encontrei base nas fontes do projeto para essa pergunta. "
                                              "Não vou responder sem fonte."}
    return {"resultados": out, "mensagem": None}
