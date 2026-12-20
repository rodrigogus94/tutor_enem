-- Esquema para SQLite (desenvolvimento). Datas guardadas como segundos Unix (inteiros).
-- Hierarquia do conteúdo: área (disciplina) > assunto > aula (vídeo). Não use ponto e vírgula em comentários:
-- o instalador separa os comandos por esse caractere.

CREATE TABLE IF NOT EXISTS usuarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    senha_hash  TEXT    NOT NULL,
    papel       TEXT    NOT NULL DEFAULT 'aluno' CHECK (papel IN ('aluno', 'admin')),
    ativo       INTEGER NOT NULL DEFAULT 1,
    criado_em   INTEGER NOT NULL,
    google_sub  TEXT    NULL UNIQUE,
    lembretes   INTEGER NOT NULL DEFAULT 0,
    ultimo_lembrete TEXT NULL,
    email_verificado INTEGER NOT NULL DEFAULT 0,
    dica_google_em INTEGER NULL,
    ia_consentimento_em INTEGER NULL,   -- quando a pessoa aceitou enviar as dúvidas ao provedor de IA
    ia_chave TEXT NULL,                 -- chave da conta própria (OpenRouter), CIFRADA, nunca em texto aberto
    ia_conectada_em INTEGER NULL
);

-- Histórico do chat de dúvidas por assunto. usuario_id 0 = aluno local (uso em um só computador).
CREATE TABLE IF NOT EXISTS chat_mensagens (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id  INTEGER NOT NULL DEFAULT 0,
    assunto_id  INTEGER NOT NULL REFERENCES assuntos (id) ON DELETE CASCADE,
    area        TEXT    NOT NULL,
    pergunta    TEXT    NOT NULL,
    resposta    TEXT    NOT NULL,
    fontes      TEXT    NULL,
    origem      TEXT    NOT NULL,
    rotulo      TEXT    NULL,
    modelo      TEXT    NULL,
    resposta_id INTEGER NULL,
    util        INTEGER NULL,
    criado_em   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_usuario_assunto ON chat_mensagens (usuario_id, assunto_id, id);

-- Cronograma de estudo até o Enem (D40): um por aluno (gerar de novo substitui). usuario_id 0 = aluno local.
CREATE TABLE IF NOT EXISTS cronogramas (
    usuario_id   INTEGER PRIMARY KEY,
    criado_em    INTEGER NOT NULL,
    inicio       TEXT    NOT NULL,
    fim          TEXT    NOT NULL,
    config       TEXT    NOT NULL,
    origem       TEXT    NOT NULL,
    rotulo       TEXT    NULL,
    resumo       TEXT    NULL,
    dicas        TEXT    NULL,
    avisos       TEXT    NULL,
    estatisticas TEXT    NULL,
    dias         TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS areas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT    NOT NULL UNIQUE,
    nome          TEXT    NOT NULL,
    ordem         INTEGER NOT NULL DEFAULT 0,
    sigla_matriz  TEXT    NULL
);

CREATE TABLE IF NOT EXISTS assuntos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id    INTEGER NOT NULL REFERENCES areas (id),
    slug       TEXT    NOT NULL,
    nome       TEXT    NOT NULL,
    descricao  TEXT    NULL,
    texto      TEXT    NULL,
    ordem      INTEGER NOT NULL DEFAULT 0,
    UNIQUE (area_id, slug)
);
CREATE INDEX IF NOT EXISTS idx_assuntos_area ON assuntos (area_id, ordem);

-- Habilidades da Matriz de Referência do Enem (texto oficial, com a fonte em `metadados`).
CREATE TABLE IF NOT EXISTS habilidades (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id      INTEGER NOT NULL REFERENCES areas (id),
    codigo       TEXT    NOT NULL,
    competencia  INTEGER NULL,
    descricao    TEXT    NOT NULL,
    UNIQUE (area_id, codigo)
);

CREATE TABLE IF NOT EXISTS assunto_habilidade (
    assunto_id    INTEGER NOT NULL REFERENCES assuntos (id) ON DELETE CASCADE,
    habilidade_id INTEGER NOT NULL REFERENCES habilidades (id),
    PRIMARY KEY (assunto_id, habilidade_id)
);

-- Competências da redação (Cartilha do Participante do Inep) que um assunto de redação trabalha.
CREATE TABLE IF NOT EXISTS assunto_competencia_redacao (
    assunto_id  INTEGER NOT NULL REFERENCES assuntos (id) ON DELETE CASCADE,
    numero      INTEGER NOT NULL,
    titulo      TEXT    NOT NULL,
    PRIMARY KEY (assunto_id, numero)
);

CREATE TABLE IF NOT EXISTS metadados (
    chave  TEXT PRIMARY KEY,
    valor  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS aulas (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id        INTEGER NOT NULL REFERENCES areas (id),
    assunto_id     INTEGER NOT NULL REFERENCES assuntos (id),
    titulo         TEXT    NOT NULL,
    youtube_id     TEXT    NOT NULL CHECK (length(youtube_id) = 11),
    inicio_seg     INTEGER NOT NULL DEFAULT 0,
    duracao_min    INTEGER NULL,
    resumo         TEXT    NULL,
    canal          TEXT    NULL,
    titulo_video   TEXT    NULL,
    revisada       INTEGER NOT NULL DEFAULT 0 CHECK (revisada IN (0, 1)),
    ordem          INTEGER NOT NULL DEFAULT 0,
    publicada      INTEGER NOT NULL DEFAULT 0,
    criado_em      INTEGER NOT NULL,
    atualizado_em  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_aulas_area ON aulas (area_id, ordem);
CREATE INDEX IF NOT EXISTS idx_aulas_assunto ON aulas (assunto_id, ordem);

-- Progresso do aluno. usuario_id = 0 é o aluno local (sem login). Quem entra com o Google tem o seu próprio progresso.
CREATE TABLE IF NOT EXISTS progresso (
    usuario_id     INTEGER NOT NULL DEFAULT 0,
    aula_id        INTEGER NOT NULL REFERENCES aulas (id) ON DELETE CASCADE,
    status         TEXT    NOT NULL CHECK (status IN ('andamento', 'concluida')),
    atualizado_em  INTEGER NOT NULL,
    PRIMARY KEY (usuario_id, aula_id)
);

CREATE TABLE IF NOT EXISTS login_tentativas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    chave      TEXT    NOT NULL,
    criado_em  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_tentativas ON login_tentativas (chave, criado_em);

-- Questões do Enem para praticar no próprio site (D47). O conteúdo vem de database/questoes.json (python scripts/export_site_questoes.py):
-- o id é o mesmo da questão no app de questões. Nada aqui guarda o enunciado: a questão é a imagem em public/assets/questoes/.
CREATE TABLE IF NOT EXISTS matriz_habilidades (
    chave        TEXT    PRIMARY KEY,                 -- "MT-H3": área do app + código da Matriz de Referência
    area         TEXT    NOT NULL,
    codigo       TEXT    NOT NULL,
    competencia  INTEGER NULL,
    descricao    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS questoes (
    id          INTEGER PRIMARY KEY,
    area        TEXT    NOT NULL,                     -- MT, LC, CN ou CH
    ano         INTEGER NOT NULL,
    numero      INTEGER NOT NULL,
    gabarito    TEXT    NOT NULL CHECK (gabarito IN ('A', 'B', 'C', 'D', 'E')),
    habilidade  TEXT    NOT NULL REFERENCES matriz_habilidades (chave),
    imagem      TEXT    NOT NULL,                     -- nome do arquivo em public/assets/questoes/
    link_prova  TEXT    NULL                          -- a prova original no site do Inep
);
CREATE INDEX IF NOT EXISTS idx_questoes_habilidade ON questoes (habilidade);
CREATE INDEX IF NOT EXISTS idx_questoes_area ON questoes (area);

-- Respostas de cada pessoa (usuario_id = 0 é o aluno local, sem login). Várias tentativas da mesma questão são permitidas.
CREATE TABLE IF NOT EXISTS respostas_questoes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id  INTEGER NOT NULL DEFAULT 0,
    questao_id  INTEGER NOT NULL REFERENCES questoes (id) ON DELETE CASCADE,
    marcada     TEXT    NOT NULL CHECK (marcada IN ('A', 'B', 'C', 'D', 'E')),
    acertou     INTEGER NOT NULL CHECK (acertou IN (0, 1)),
    criado_em   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_respostas_questoes ON respostas_questoes (usuario_id, questao_id);

