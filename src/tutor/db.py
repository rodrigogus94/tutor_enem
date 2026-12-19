"""Banco SQLite local: esquema e inserções com trava de fonte.

Uma só camada de acesso, sem ORM. As travas ficam no banco (NOT NULL, CHECK e
chaves estrangeiras) e também no validador, para falhar cedo e com mensagem clara.
"""
from __future__ import annotations

import json
import sqlite3

from tutor.ingest.validator import (
    ensure_valid_generated_meta,
    ensure_valid_source,
)

ORIGINS = ("citada", "autoral", "gerada")

# Regra comum às tabelas de explicação: toda explicação tem fonte; a gerada
# guarda ainda modelo, data e trechos usados.
_EXPLANATION_CHECKS = """
    origem TEXT NOT NULL CHECK (origem IN ('citada','autoral','gerada')),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    modelo TEXT,
    gerada_em TEXT,
    trechos_usados TEXT,
    revisada INTEGER NOT NULL DEFAULT 0 CHECK (revisada IN (0,1)),
    CHECK (origem <> 'gerada' OR (modelo IS NOT NULL AND gerada_em IS NOT NULL AND trechos_usados IS NOT NULL))
"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    document TEXT NOT NULL CHECK (length(trim(document)) > 0),
    locator TEXT NOT NULL CHECK (length(trim(locator)) > 0),
    year INTEGER NOT NULL,
    license TEXT NOT NULL CHECK (length(trim(license)) > 0),
    accessed_at TEXT NOT NULL,
    file_hash TEXT NOT NULL CHECK (length(file_hash) = 64),
    UNIQUE (file_hash, locator)
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY,
    area TEXT NOT NULL CHECK (area IN ('LC','CH','CN','MT')),
    competencia INTEGER NOT NULL,
    codigo TEXT NOT NULL,
    descricao TEXT NOT NULL,
    peso REAL NOT NULL DEFAULT 0,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    UNIQUE (area, codigo)
);

CREATE TABLE IF NOT EXISTS skill_prereqs (
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    prereq_id INTEGER NOT NULL REFERENCES skills(id),
    revisado_por TEXT,
    PRIMARY KEY (skill_id, prereq_id),
    CHECK (skill_id <> prereq_id)
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    area TEXT NOT NULL CHECK (area IN ('LC','CH','CN','MT')),
    ano INTEGER NOT NULL,
    numero_questao INTEGER NOT NULL,
    enunciado TEXT NOT NULL,
    alternativas TEXT NOT NULL,
    gabarito TEXT NOT NULL CHECK (gabarito IN ('A','B','C','D','E')),
    imagem_path TEXT,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    elo_dificuldade REAL,
    taxa_acerto_inep REAL CHECK (taxa_acerto_inep IS NULL OR (taxa_acerto_inep > 0 AND taxa_acerto_inep < 1)),
    co_item INTEGER,          -- código do item na tabela ITENS_PROVA do Inep
    co_prova INTEGER,         -- código da prova (caderno) no Inep
    nu_param_a REAL,          -- parâmetros TRI do Inep, quando existirem
    nu_param_b REAL,
    nu_param_c REAL,
    UNIQUE (ano, area, numero_questao)
);

-- Distribuição das alternativas marcadas pelos participantes (microdados do Inep).
CREATE TABLE IF NOT EXISTS item_alt_stats (
    item_id INTEGER NOT NULL REFERENCES items(id),
    alternativa TEXT NOT NULL CHECK (alternativa IN ('A','B','C','D','E','BRANCO')),
    n INTEGER NOT NULL CHECK (n >= 0),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    PRIMARY KEY (item_id, alternativa)
);

CREATE TABLE IF NOT EXISTS explanations (
    id INTEGER PRIMARY KEY,
    item_id INTEGER REFERENCES items(id),
    skill_id INTEGER REFERENCES skills(id),
    texto TEXT NOT NULL,
    {_EXPLANATION_CHECKS},
    CHECK (item_id IS NOT NULL OR skill_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS alt_explanations (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items(id),
    alternativa TEXT NOT NULL CHECK (alternativa IN ('A','B','C','D','E')),
    texto TEXT NOT NULL,
    {_EXPLANATION_CHECKS},
    UNIQUE (item_id, alternativa, origem)
);

CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    url TEXT NOT NULL,
    inicio_s INTEGER NOT NULL CHECK (inicio_s >= 0),
    fim_s INTEGER NOT NULL,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    source_id INTEGER NOT NULL REFERENCES sources(id),
    CHECK (fim_s > inicio_s)
);

CREATE TABLE IF NOT EXISTS student_skill (
    skill_id INTEGER PRIMARY KEY REFERENCES skills(id),
    p_domina REAL NOT NULL CHECK (p_domina BETWEEN 0 AND 1),
    elo_aluno REAL NOT NULL DEFAULT 1500,   -- rating efetivo (geral + desvio) na última prática
    ultima_pratica TEXT,
    desvio_elo REAL                          -- desvio da habilidade em relação ao rating geral
);

-- Estado do aluno que vale para todas as habilidades (ex.: 'elo_geral').
CREATE TABLE IF NOT EXISTS student_global (
    chave TEXT PRIMARY KEY,
    valor REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items(id),
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    marcada TEXT CHECK (marcada IN ('A','B','C','D','E')),
    acertou INTEGER NOT NULL CHECK (acertou IN (0,1)),
    contexto TEXT NOT NULL DEFAULT 'sessao',
    tempo_s REAL,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_queue (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    proxima_revisao TEXT NOT NULL,
    intervalo REAL NOT NULL,
    facilidade REAL NOT NULL,
    repeticoes INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS study_plan (
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL,
    skill_id INTEGER REFERENCES skills(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('revisao','explicacao','reforco','pratica','video','redacao','provao')),
    duracao_min INTEGER NOT NULL CHECK (duracao_min > 0),
    feito INTEGER NOT NULL DEFAULT 0 CHECK (feito IN (0,1)),
    quantidade INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mock_exams (
    id INTEGER PRIMARY KEY,
    modo TEXT NOT NULL CHECK (modo IN ('diagnostico','oficial','montado')),
    data TEXT NOT NULL,
    nota_por_area TEXT,
    estimativa_tri TEXT,
    ano INTEGER,               -- prova oficial: ano do Inep
    area TEXT NOT NULL DEFAULT 'MT',   -- área da prova (LC, CH, CN, MT)
    inicio TEXT,
    limite_min INTEGER,
    fim TEXT
);

CREATE TABLE IF NOT EXISTS mock_exam_items (
    mock_exam_id INTEGER NOT NULL REFERENCES mock_exams(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    ordem INTEGER NOT NULL,
    marcada TEXT CHECK (marcada IN ('A','B','C','D','E')),
    PRIMARY KEY (mock_exam_id, item_id)
);

CREATE TABLE IF NOT EXISTS essays (
    id INTEGER PRIMARY KEY,
    texto TEXT NOT NULL,
    linhas INTEGER,
    copia_detectada INTEGER,
    autoavaliacao TEXT,
    nota_ia TEXT,
    faixa TEXT,
    provedor TEXT,
    leituras TEXT,
    criado_em TEXT NOT NULL
);

-- Configuração de provedores de geração. Nunca guarda chave de API.
CREATE TABLE IF NOT EXISTS providers (
    nome TEXT PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('api','local')),
    modelo TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 0 CHECK (ativo IN (0,1)),
    validado_redacao INTEGER NOT NULL DEFAULT 0 CHECK (validado_redacao IN (0,1))
);
"""


def connect(path: str = ":memory:", check_same_thread: bool = True) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    # migração: bancos criados antes da agenda não têm a coluna `quantidade`
    cols = {r[1] for r in conn.execute("PRAGMA table_info(study_plan)")}
    if "quantidade" not in cols:
        conn.execute("ALTER TABLE study_plan ADD COLUMN quantidade INTEGER NOT NULL DEFAULT 0")
    skill_cols = {r[1] for r in conn.execute("PRAGMA table_info(student_skill)")}
    if "desvio_elo" not in skill_cols:
        conn.execute("ALTER TABLE student_skill ADD COLUMN desvio_elo REAL")
    mock_cols = {r[1] for r in conn.execute("PRAGMA table_info(mock_exams)")}
    for col, typ in (("ano", "INTEGER"), ("inicio", "TEXT"), ("limite_min", "INTEGER"), ("fim", "TEXT"),
                     ("area", "TEXT NOT NULL DEFAULT 'MT'")):
        if col not in mock_cols:
            conn.execute(f"ALTER TABLE mock_exams ADD COLUMN {col} {typ}")
    conn.commit()


def add_source(conn: sqlite3.Connection, rec: dict) -> int:
    ensure_valid_source(rec)
    cur = conn.execute(
        "INSERT INTO sources (document, locator, year, license, accessed_at, file_hash)"
        " VALUES (?,?,?,?,?,?)",
        (rec["document"], rec["locator"], rec["year"], rec["license"],
         rec["accessed_at"], rec["file_hash"]),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_skill(conn: sqlite3.Connection, rec: dict, source_id: int) -> int:
    cur = conn.execute(
        "INSERT INTO skills (area, competencia, codigo, descricao, peso, source_id)"
        " VALUES (?,?,?,?,?,?)",
        (rec["area"], rec["competencia"], rec["codigo"], rec["descricao"],
         rec.get("peso", 0), source_id),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_item(conn: sqlite3.Connection, rec: dict, skill_id: int, source_id: int) -> int:
    cur = conn.execute(
        "INSERT INTO items (area, ano, numero_questao, enunciado, alternativas, gabarito,"
        " imagem_path, skill_id, source_id, elo_dificuldade, taxa_acerto_inep,"
        " co_item, co_prova, nu_param_a, nu_param_b, nu_param_c)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (rec["area"], rec["ano"], rec["numero_questao"], rec["enunciado"],
         json.dumps(rec["alternativas"], ensure_ascii=False), rec["gabarito"],
         rec.get("imagem_path"), skill_id, source_id,
         rec.get("elo_dificuldade"), rec.get("taxa_acerto_inep"),
         rec.get("co_item"), rec.get("co_prova"),
         rec.get("nu_param_a"), rec.get("nu_param_b"), rec.get("nu_param_c")),
    )
    conn.commit()
    return int(cur.lastrowid)


def _generated_columns(origem: str, generated: dict | None) -> tuple:
    if origem == "gerada":
        ensure_valid_generated_meta(generated or {})
        assert generated is not None
        return (generated["model"], generated["generated_at"],
                json.dumps(generated["snippets_used"], ensure_ascii=False),
                int(generated["reviewed"]))
    return (None, None, None, 0)


def add_explanation(
    conn: sqlite3.Connection, *, texto: str, origem: str, source_id: int | None,
    item_id: int | None = None, skill_id: int | None = None, generated: dict | None = None,
) -> int:
    modelo, gerada_em, trechos, revisada = _generated_columns(origem, generated)
    cur = conn.execute(
        "INSERT INTO explanations (item_id, skill_id, texto, origem, source_id, modelo,"
        " gerada_em, trechos_usados, revisada) VALUES (?,?,?,?,?,?,?,?,?)",
        (item_id, skill_id, texto, origem, source_id, modelo, gerada_em, trechos, revisada),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_alt_explanation(
    conn: sqlite3.Connection, *, item_id: int, alternativa: str, texto: str, origem: str,
    source_id: int | None, generated: dict | None = None,
) -> int:
    modelo, gerada_em, trechos, revisada = _generated_columns(origem, generated)
    cur = conn.execute(
        "INSERT INTO alt_explanations (item_id, alternativa, texto, origem, source_id, modelo,"
        " gerada_em, trechos_usados, revisada) VALUES (?,?,?,?,?,?,?,?,?)",
        (item_id, alternativa, texto, origem, source_id, modelo, gerada_em, trechos, revisada),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_video(
    conn: sqlite3.Connection, *, titulo: str, url: str, inicio_s: int, fim_s: int,
    skill_id: int, source_id: int,
) -> int:
    """Só link e minutagem. Nunca baixamos vídeos."""
    cur = conn.execute(
        "INSERT INTO videos (titulo, url, inicio_s, fim_s, skill_id, source_id)"
        " VALUES (?,?,?,?,?,?)",
        (titulo, url, inicio_s, fim_s, skill_id, source_id),
    )
    conn.commit()
    return int(cur.lastrowid)
