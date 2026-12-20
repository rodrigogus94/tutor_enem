"""Índice e respostas salvas de UMA área (um arquivo SQLite por área: `data/ai/<área>.db`).

- `chunks` + `chunks_fts`: os trechos da área, com busca por palavras (FTS5/BM25) e por similaridade TF-IDF.
- Recuperação híbrida: as duas listas se fundem por Reciprocal Rank Fusion (RRF). Se houver vetores densos
  (um embedder opcional, por exemplo BGE-M3 via Ollama), entram como um terceiro ranking.
- `respostas`: o que a IA já respondeu. A mesma pergunta (ou uma muito parecida, com os mesmos números) volta do
  banco, sem chamar o modelo de novo. Cada resposta guarda modelo, versão do prompt e versão do conteúdo; se o
  texto de apoio mudar, as respostas antigas deixam de valer.
- `uso`: chamadas e tokens por dia, para o orçamento diário.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from tutor.ai.corpus import Corpus
from tutor.ai.textutil import Idf, content_words, cosine, features, numbers, query_words, question_key, stem

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY, topic TEXT NOT NULL, topic_name TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
    source TEXT NOT NULL, kind TEXT NOT NULL, ordem INTEGER NOT NULL, vetor TEXT NOT NULL, denso TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    texto, titulo, topic UNINDEXED, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS respostas (
    id INTEGER PRIMARY KEY, chave TEXT NOT NULL UNIQUE, topic TEXT NOT NULL, tipo TEXT NOT NULL DEFAULT 'duvida',
    pergunta TEXT NOT NULL, pergunta_norm TEXT NOT NULL, vetor TEXT NOT NULL, resposta TEXT NOT NULL, fontes TEXT NOT NULL,
    modelo TEXT NOT NULL, provedor TEXT NOT NULL, prompt_versao TEXT NOT NULL, corpus_versao TEXT NOT NULL,
    tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0, custo_usd REAL NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL, usos INTEGER NOT NULL DEFAULT 0, util_pos INTEGER NOT NULL DEFAULT 0,
    util_neg INTEGER NOT NULL DEFAULT 0, revisada INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS respostas_topic ON respostas (topic, corpus_versao, prompt_versao);
CREATE TABLE IF NOT EXISTS uso (
    dia TEXT NOT NULL, provedor TEXT NOT NULL, modelo TEXT NOT NULL, chamadas INTEGER NOT NULL DEFAULT 0,
    tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0, custo_usd REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (dia, provedor, modelo)
);
"""


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass
class Hit:
    id: int
    topic: str
    topic_name: str
    title: str
    text: str
    source: str
    kind: str
    cos: float
    rrf: float


@dataclass
class Retrieval:
    hits: list[Hit]
    top_cos: float
    coverage: float          # fração das palavras de CONTEÚDO da pergunta (sem números e fórmulas) que aparecem nos trechos devolvidos
    coverage_x: float = 0.0  # a mesma cobertura, contando também os termos de apoio do glossário (só vale quando o glossário já provou que é do assunto)
    dense_top: float = 0.0   # maior similaridade densa (embeddings) entre a pergunta e os trechos devolvidos; 0 sem embeddings


def _fts_query(query: str) -> str | None:
    stems = list(dict.fromkeys(stem(w) for w in content_words(query)))
    return " OR ".join(f'"{s}"*' for s in stems) if stems else None


def _dense_cos(a: list[float], b: list[float]) -> float:
    num = sum(x * y for x, y in zip(a, b))
    den = (sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5)
    return num / den if den else 0.0


class AreaStore:
    def __init__(self, path: str | Path = ":memory:", embedder: Embedder | None = None) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.embedder = embedder
        with self.lock:
            self.conn.executescript(SCHEMA)
            self._idf = self._load_idf()

    # ---------------------------------------------------------------- índice
    def _meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT valor FROM meta WHERE chave=?", (key,)).fetchone()
        return row["valor"] if row else None

    def _set_meta(self, key: str, value: str) -> None:
        self.conn.execute("INSERT INTO meta (chave, valor) VALUES (?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
                          (key, value))

    def _load_idf(self) -> Idf | None:
        raw = self._meta("idf")
        return Idf.from_json(json.loads(raw)) if raw else None

    @property
    def corpus_version(self) -> str:
        return self._meta("corpus_versao") or ""

    def count_chunks(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def build(self, corpus: Corpus, area: str) -> int:
        """Recria o índice da área a partir do corpus. As respostas salvas ficam (as de outra versão não são servidas)."""
        chunks = [c for c in corpus.chunks if c.area == area]
        feats = [features(f"{c.title} {c.text}") for c in chunks]
        idf = Idf.fit(feats)
        dense: list[list[float]] | None = None
        if self.embedder is not None and chunks:
            dense = self.embedder.embed([f"{c.title}. {c.text}" for c in chunks])
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM chunks")
            self.conn.execute("DELETE FROM chunks_fts")
            for i, (c, f) in enumerate(zip(chunks, feats), 1):
                self.conn.execute(
                    "INSERT INTO chunks (id, topic, topic_name, title, text, source, kind, ordem, vetor, denso) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (i, c.topic, c.topic_name, c.title, c.text, c.source, c.kind, c.order,
                     json.dumps(idf.vector(f)), json.dumps(dense[i - 1]) if dense else None))
                self.conn.execute("INSERT INTO chunks_fts (rowid, texto, titulo, topic) VALUES (?,?,?,?)",
                                  (i, c.text, c.title, c.topic))
            self._set_meta("idf", json.dumps(idf.to_json()))
            self._set_meta("corpus_versao", corpus.version)
            self._set_meta("embedder", self.embedder.name if self.embedder and dense else "")
            self._set_meta("construido_em", datetime.now().isoformat(timespec="seconds"))
        self._idf = idf
        return len(chunks)

    # ----------------------------------------------------------- recuperação
    def retrieve(self, query: str, topic: str | None = None, k: int = 4, videos: bool | None = None, extra: str = "") -> Retrieval:
        """`videos`: inclui o trecho com a lista de videoaulas. Padrão: só se a pergunta falar de vídeo ou aula.
        `extra`: termos de apoio do glossário do assunto (D44b), que entram na busca junto com a pergunta ("abre pra cima" -> concavidade)."""
        if self._idf is None:
            return Retrieval([], 0.0, 0.0)
        full_query = f"{query} {extra}".strip() if extra else query
        with self.lock:
            if videos is None:
                videos = bool(re.search(r"v[ií]deo|aula|assistir|canal", query, re.IGNORECASE))
            rows = self.conn.execute("SELECT * FROM chunks WHERE 1=1" + (" AND topic=?" if topic else "") + ("" if videos else " AND kind <> 'aulas'"),
                                     (topic,) if topic else ()).fetchall()
            if not rows:
                return Retrieval([], 0.0, 0.0)
            qvec = self._idf.vector(features(full_query, query=True))
            cos = {r["id"]: cosine(qvec, json.loads(r["vetor"])) for r in rows}
            lex_ids: list[int] = []
            fq = _fts_query(full_query)
            if fq:
                sql = "SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ?" + (" AND topic = ?" if topic else "") + " ORDER BY bm25(chunks_fts) LIMIT 30"
                lex_ids = [r[0] for r in self.conn.execute(sql, (fq, topic) if topic else (fq,))]
            dense_ids: list[int] = []
            dense_cos: dict[int, float] = {}
            if self.embedder is not None and self._meta("embedder"):
                try:
                    qd = self.embedder.embed([query])[0]
                    dense_cos = {r["id"]: _dense_cos(qd, json.loads(r["denso"])) for r in rows if r["denso"]}
                    dense_ids = [i for i, _ in sorted(dense_cos.items(), key=lambda x: -x[1])[:30]]
                except Exception:                      # embedder fora do ar: segue só com palavras e TF-IDF
                    dense_ids, dense_cos = [], {}
        cos_rank = [i for i, c in sorted(cos.items(), key=lambda x: -x[1]) if c > 0][:30]
        rrf: dict[int, float] = {}
        for ranking in (lex_ids, cos_rank, dense_ids):
            for pos, cid in enumerate(ranking, 1):
                rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (60 + pos)
        by_id = {r["id"]: r for r in rows}
        rrf = {i: v for i, v in rrf.items() if i in by_id}
        top = sorted(rrf, key=lambda i: (-rrf[i], -cos[i]))[:k]
        hits = [Hit(i, by_id[i]["topic"], by_id[i]["topic_name"], by_id[i]["title"], by_id[i]["text"], by_id[i]["source"],
                    by_id[i]["kind"], round(cos[i], 4), round(rrf[i], 5)) for i in top]
        got = {stem(w) for h in hits for w in query_words(h.text + " " + h.title)}

        def cover(text: str) -> float:
            stems = {stem(w) for w in content_words(text)}
            return len(stems & got) / len(stems) if stems else 0.0
        return Retrieval(hits, max((h.cos for h in hits), default=0.0), round(cover(query), 3), round(cover(full_query), 3),
                         max((dense_cos.get(h.id, 0.0) for h in hits), default=0.0))

    # -------------------------------------------------------------- respostas
    @staticmethod
    def answer_key(topic: str, kind: str, question: str, corpus_version: str, prompt_version: str) -> str:
        return hashlib.sha256(f"{topic}|{kind}|{question_key(question)}|{corpus_version}|{prompt_version}".encode()).hexdigest()

    def find_answer(self, topic: str, kind: str, question: str, corpus_version: str, prompt_version: str,
                    semantic_threshold: float | None = 0.9) -> tuple[sqlite3.Row, float] | None:
        """Resposta salva para a pergunta: igual (chave exata) ou, no tipo 'duvida', muito parecida e com os mesmos números."""
        key = self.answer_key(topic, kind, question, corpus_version, prompt_version)
        with self.lock:
            row = self.conn.execute("SELECT * FROM respostas WHERE chave=?", (key,)).fetchone()
            if row and not self._disliked(row):
                return row, 1.0
            if semantic_threshold is None or kind != "duvida" or self._idf is None:
                return None
            qvec = self._idf.vector(features(question, query=True))
            qnum = numbers(question)
            best, best_row = 0.0, None
            for r in self.conn.execute("SELECT * FROM respostas WHERE topic=? AND tipo=? AND corpus_versao=? AND prompt_versao=?",
                                       (topic, kind, corpus_version, prompt_version)):
                if self._disliked(r) or numbers(r["pergunta"]) != qnum:
                    continue
                sim = cosine(qvec, json.loads(r["vetor"]))
                if sim > best:
                    best, best_row = sim, r
            if best_row is not None and best >= semantic_threshold:
                return best_row, round(best, 3)
        return None

    @staticmethod
    def _disliked(row: sqlite3.Row) -> bool:
        return row["util_neg"] >= 2 and row["util_neg"] > row["util_pos"]

    def save_answer(self, *, topic: str, kind: str, question: str, answer: str, sources: list[dict], model: str,
                    provider: str, corpus_version: str, prompt_version: str, tokens_in: int, tokens_out: int,
                    cost_usd: float) -> int:
        key = self.answer_key(topic, kind, question, corpus_version, prompt_version)
        vec = json.dumps(self._idf.vector(features(question, query=True))) if self._idf else "{}"
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO respostas (chave, topic, tipo, pergunta, pergunta_norm, vetor, resposta, fontes, modelo, provedor,"
                " prompt_versao, corpus_versao, tokens_in, tokens_out, custo_usd, criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(chave) DO UPDATE SET resposta=excluded.resposta, fontes=excluded.fontes, modelo=excluded.modelo,"
                " provedor=excluded.provedor, tokens_in=excluded.tokens_in, tokens_out=excluded.tokens_out,"
                " custo_usd=excluded.custo_usd, criado_em=excluded.criado_em, util_pos=0, util_neg=0",
                (key, topic, kind, question, question_key(question), vec, answer, json.dumps(sources, ensure_ascii=False),
                 model, provider, prompt_version, corpus_version, tokens_in, tokens_out, cost_usd,
                 datetime.now().isoformat(timespec="seconds")))
            return self.conn.execute("SELECT id FROM respostas WHERE chave=?", (key,)).fetchone()[0]

    def touch_answer(self, answer_id: int) -> None:
        with self.lock, self.conn:
            self.conn.execute("UPDATE respostas SET usos = usos + 1 WHERE id=?", (answer_id,))

    def rate_answer(self, answer_id: int, useful: bool) -> bool:
        col = "util_pos" if useful else "util_neg"
        with self.lock, self.conn:
            return self.conn.execute(f"UPDATE respostas SET {col} = {col} + 1 WHERE id=?", (answer_id,)).rowcount > 0

    def get_answer(self, answer_id: int) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute("SELECT * FROM respostas WHERE id=?", (answer_id,)).fetchone()

    # ------------------------------------------------------------------- uso
    def record_usage(self, provider: str, model: str, tokens_in: int, tokens_out: int, cost_usd: float) -> None:
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO uso (dia, provedor, modelo, chamadas, tokens_in, tokens_out, custo_usd) VALUES (?,?,?,1,?,?,?)"
                " ON CONFLICT(dia, provedor, modelo) DO UPDATE SET chamadas=chamadas+1, tokens_in=tokens_in+excluded.tokens_in,"
                " tokens_out=tokens_out+excluded.tokens_out, custo_usd=custo_usd+excluded.custo_usd",
                (datetime.now().date().isoformat(), provider, model, tokens_in, tokens_out, cost_usd))

    def usage_today(self) -> dict:
        with self.lock:
            r = self.conn.execute("SELECT COALESCE(SUM(chamadas),0) c, COALESCE(SUM(tokens_in),0) i, COALESCE(SUM(tokens_out),0) o,"
                                  " COALESCE(SUM(custo_usd),0) usd FROM uso WHERE dia=?",
                                  (datetime.now().date().isoformat(),)).fetchone()
        return {"chamadas": r["c"], "tokens_in": r["i"], "tokens_out": r["o"], "custo_usd": round(r["usd"], 6)}

    def stats(self) -> dict:
        with self.lock:
            r = self.conn.execute("SELECT COUNT(*) n, COALESCE(SUM(usos),0) u, COALESCE(SUM(custo_usd),0) usd FROM respostas").fetchone()
        return {"trechos": self.count_chunks(), "respostas_salvas": r["n"], "reaproveitadas": r["u"],
                "custo_total_usd": round(r["usd"], 6), "corpus_versao": self.corpus_version}
