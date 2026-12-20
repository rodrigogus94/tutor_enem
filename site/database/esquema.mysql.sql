-- Esquema para MySQL / MariaDB (produção). Use com: mysql -u usuario -p tutor_enem < esquema.mysql.sql
-- Datas guardadas como segundos Unix, igual ao esquema SQLite, para o mesmo código PHP funcionar nos dois.
-- Hierarquia do conteúdo: área (disciplina) > assunto > aula (vídeo).

CREATE TABLE IF NOT EXISTS usuarios (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    nome        VARCHAR(120) NOT NULL,
    email       VARCHAR(254) NOT NULL,
    senha_hash  VARCHAR(255) NOT NULL,
    papel       ENUM('aluno', 'admin') NOT NULL DEFAULT 'aluno',
    ativo       TINYINT(1) NOT NULL DEFAULT 1,
    criado_em   INT UNSIGNED NOT NULL,
    google_sub  VARCHAR(64) NULL,
    lembretes   TINYINT(1) NOT NULL DEFAULT 0,
    ultimo_lembrete VARCHAR(10) NULL,
    email_verificado TINYINT(1) NOT NULL DEFAULT 0,
    dica_google_em INT UNSIGNED NULL,
    ia_consentimento_em INT UNSIGNED NULL,
    ia_chave TEXT NULL,
    ia_conectada_em INT UNSIGNED NULL,
    UNIQUE KEY uq_usuarios_email (email),
    UNIQUE KEY uq_usuarios_google (google_sub)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS areas (
    id            INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    slug          VARCHAR(40)  NOT NULL,
    nome          VARCHAR(80)  NOT NULL,
    ordem         INT NOT NULL DEFAULT 0,
    sigla_matriz  VARCHAR(4) NULL,
    UNIQUE KEY uq_areas_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS assuntos (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    area_id    INT UNSIGNED NOT NULL,
    slug       VARCHAR(80)  NOT NULL,
    nome       VARCHAR(160) NOT NULL,
    descricao  VARCHAR(500) NULL,
    texto      TEXT NULL,
    ordem      INT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_assuntos_slug (area_id, slug),
    KEY idx_assuntos_area (area_id, ordem),
    CONSTRAINT fk_assuntos_area FOREIGN KEY (area_id) REFERENCES areas (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS habilidades (
    id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    area_id      INT UNSIGNED NOT NULL,
    codigo       VARCHAR(8) NOT NULL,
    competencia  INT NULL,
    descricao    TEXT NOT NULL,
    UNIQUE KEY uq_habilidades (area_id, codigo),
    CONSTRAINT fk_habilidades_area FOREIGN KEY (area_id) REFERENCES areas (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS assunto_habilidade (
    assunto_id    INT UNSIGNED NOT NULL,
    habilidade_id INT UNSIGNED NOT NULL,
    PRIMARY KEY (assunto_id, habilidade_id),
    CONSTRAINT fk_ah_assunto FOREIGN KEY (assunto_id) REFERENCES assuntos (id) ON DELETE CASCADE,
    CONSTRAINT fk_ah_habilidade FOREIGN KEY (habilidade_id) REFERENCES habilidades (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS assunto_competencia_redacao (
    assunto_id  INT UNSIGNED NOT NULL,
    numero      TINYINT UNSIGNED NOT NULL,
    titulo      VARCHAR(300) NOT NULL,
    PRIMARY KEY (assunto_id, numero),
    CONSTRAINT fk_acr_assunto FOREIGN KEY (assunto_id) REFERENCES assuntos (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS metadados (
    chave  VARCHAR(60) NOT NULL PRIMARY KEY,
    valor  TEXT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS aulas (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    area_id        INT UNSIGNED NOT NULL,
    assunto_id     INT UNSIGNED NOT NULL,
    titulo         VARCHAR(160) NOT NULL,
    youtube_id     CHAR(11)     NOT NULL,
    inicio_seg     INT UNSIGNED NOT NULL DEFAULT 0,
    duracao_min    SMALLINT UNSIGNED NULL,
    resumo         TEXT NULL,
    canal          VARCHAR(200) NULL,
    titulo_video   VARCHAR(300) NULL,
    revisada       TINYINT(1) NOT NULL DEFAULT 0,
    ordem          INT NOT NULL DEFAULT 0,
    publicada      TINYINT(1) NOT NULL DEFAULT 0,
    criado_em      INT UNSIGNED NOT NULL,
    atualizado_em  INT UNSIGNED NOT NULL,
    KEY idx_aulas_area (area_id, ordem),
    KEY idx_aulas_assunto (assunto_id, ordem),
    CONSTRAINT fk_aulas_area FOREIGN KEY (area_id) REFERENCES areas (id),
    CONSTRAINT fk_aulas_assunto FOREIGN KEY (assunto_id) REFERENCES assuntos (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS progresso (
    usuario_id     INT UNSIGNED NOT NULL DEFAULT 0,
    aula_id        INT UNSIGNED NOT NULL,
    status         ENUM('andamento', 'concluida') NOT NULL,
    atualizado_em  INT UNSIGNED NOT NULL,
    PRIMARY KEY (usuario_id, aula_id),
    CONSTRAINT fk_progresso_aula FOREIGN KEY (aula_id) REFERENCES aulas (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS login_tentativas (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    chave      CHAR(64)     NOT NULL,
    criado_em  INT UNSIGNED NOT NULL,
    KEY idx_login_tentativas (chave, criado_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Cronograma de estudo até o Enem (D40): um por aluno (gerar de novo substitui). usuario_id 0 = aluno local.
CREATE TABLE IF NOT EXISTS cronogramas (
    usuario_id   INT UNSIGNED NOT NULL PRIMARY KEY,
    criado_em    INT UNSIGNED NOT NULL,
    inicio       CHAR(10)     NOT NULL,
    fim          CHAR(10)     NOT NULL,
    config       TEXT         NOT NULL,
    origem       VARCHAR(10)  NOT NULL,
    rotulo       VARCHAR(300) NULL,
    resumo       TEXT         NULL,
    dicas        TEXT         NULL,
    avisos       TEXT         NULL,
    estatisticas TEXT         NULL,
    dias         MEDIUMTEXT   NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Histórico do chat de dúvidas por assunto. usuario_id 0 = aluno local (uso em um só computador).
CREATE TABLE IF NOT EXISTS chat_mensagens (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id  INT UNSIGNED NOT NULL DEFAULT 0,
    assunto_id  INT UNSIGNED NOT NULL,
    area        VARCHAR(40)  NOT NULL,
    pergunta    TEXT         NOT NULL,
    resposta    TEXT         NOT NULL,
    fontes      TEXT         NULL,
    origem      VARCHAR(20)  NOT NULL,
    rotulo      VARCHAR(200) NULL,
    modelo      VARCHAR(80)  NULL,
    resposta_id INT UNSIGNED NULL,
    util        TINYINT      NULL,
    criado_em   INT UNSIGNED NOT NULL,
    KEY idx_chat_usuario_assunto (usuario_id, assunto_id, id),
    CONSTRAINT fk_chat_assunto FOREIGN KEY (assunto_id) REFERENCES assuntos (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Questões do Enem para praticar no próprio site (D47). O conteúdo vem de database/questoes.json (python scripts/export_site_questoes.py).
CREATE TABLE IF NOT EXISTS matriz_habilidades (
    chave        VARCHAR(12)  NOT NULL PRIMARY KEY,
    area         VARCHAR(2)   NOT NULL,
    codigo       VARCHAR(6)   NOT NULL,
    competencia  INT UNSIGNED NULL,
    descricao    TEXT         NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS questoes (
    id          INT UNSIGNED NOT NULL PRIMARY KEY,
    area        VARCHAR(2)   NOT NULL,
    ano         INT UNSIGNED NOT NULL,
    numero      INT UNSIGNED NOT NULL,
    gabarito    ENUM('A', 'B', 'C', 'D', 'E') NOT NULL,
    habilidade  VARCHAR(12)  NOT NULL,
    imagem      VARCHAR(120) NOT NULL,
    link_prova  VARCHAR(255) NULL,
    KEY idx_questoes_habilidade (habilidade),
    KEY idx_questoes_area (area),
    CONSTRAINT fk_questoes_habilidade FOREIGN KEY (habilidade) REFERENCES matriz_habilidades (chave)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS respostas_questoes (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id  INT UNSIGNED NOT NULL DEFAULT 0,
    questao_id  INT UNSIGNED NOT NULL,
    marcada     ENUM('A', 'B', 'C', 'D', 'E') NOT NULL,
    acertou     TINYINT UNSIGNED NOT NULL,
    criado_em   INT UNSIGNED NOT NULL,
    KEY idx_respostas_questoes (usuario_id, questao_id),
    CONSTRAINT fk_respostas_questao FOREIGN KEY (questao_id) REFERENCES questoes (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

