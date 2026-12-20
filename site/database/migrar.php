<?php
declare(strict_types=1);

/**
 * Atualiza um banco criado ANTES do login com Google (somente linha de comando, SQLite). Não perde nada:
 *   - usuarios ganha google_sub, lembretes e ultimo_lembrete;
 *   - usuarios ganha email_verificado (1 para quem entrou pelo Google);
 *   - progresso passa a ter usuario_id (o progresso que já existe vira o do aluno local, usuario_id = 0).
 * Pode rodar mais de uma vez. Faça uma cópia do arquivo do banco antes, por segurança.
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/migrar.php [--db=C:/caminho/banco.sqlite]
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}
$opcoes = getopt('', ['db::']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}
require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';

if (!str_starts_with((string) config('db_dsn'), 'sqlite:')) {
    fwrite(STDERR, "Este script migra só SQLite. No MySQL, rode os ALTER TABLE equivalentes (veja esquema.mysql.sql).\n");
    exit(1);
}
$pdo = db();
$colunas = fn (string $t): array => array_column($pdo->query("PRAGMA table_info($t)")->fetchAll(), 'name');
$feito = [];

$u = $colunas('usuarios');
if (!in_array('google_sub', $u, true)) {
    $pdo->exec('ALTER TABLE usuarios ADD COLUMN google_sub TEXT NULL');
    $pdo->exec('CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_google ON usuarios (google_sub)');
    $feito[] = 'usuarios.google_sub';
}
if (!in_array('lembretes', $u, true)) {
    $pdo->exec('ALTER TABLE usuarios ADD COLUMN lembretes INTEGER NOT NULL DEFAULT 0');
    $feito[] = 'usuarios.lembretes';
}
if (!in_array('ultimo_lembrete', $u, true)) {
    $pdo->exec('ALTER TABLE usuarios ADD COLUMN ultimo_lembrete TEXT NULL');
    $feito[] = 'usuarios.ultimo_lembrete';
}
if (!in_array('email_verificado', $u, true)) {
    $pdo->exec('ALTER TABLE usuarios ADD COLUMN email_verificado INTEGER NOT NULL DEFAULT 0');
    $pdo->exec('UPDATE usuarios SET email_verificado = 1 WHERE google_sub IS NOT NULL');   // o Google já confirmou esses e-mails
    $feito[] = 'usuarios.email_verificado';
}
if (!in_array('dica_google_em', $u, true)) {
    $pdo->exec('ALTER TABLE usuarios ADD COLUMN dica_google_em INTEGER NULL');
    $feito[] = 'usuarios.dica_google_em';
}
foreach (['ia_consentimento_em INTEGER NULL', 'ia_chave TEXT NULL', 'ia_conectada_em INTEGER NULL'] as $definicao) {
    $nomeColuna = explode(' ', $definicao)[0];
    if (!in_array($nomeColuna, $u, true)) {
        $pdo->exec('ALTER TABLE usuarios ADD COLUMN ' . $definicao);
        $feito[] = 'usuarios.' . $nomeColuna;
    }
}
if ($pdo->query("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'chat_mensagens'")->fetchColumn() === false) {
    $pdo->exec('CREATE TABLE chat_mensagens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER NOT NULL DEFAULT 0,
        assunto_id INTEGER NOT NULL REFERENCES assuntos (id) ON DELETE CASCADE,
        area TEXT NOT NULL, pergunta TEXT NOT NULL, resposta TEXT NOT NULL, fontes TEXT NULL, origem TEXT NOT NULL,
        rotulo TEXT NULL, modelo TEXT NULL, resposta_id INTEGER NULL, util INTEGER NULL, criado_em INTEGER NOT NULL)');
    $pdo->exec('CREATE INDEX idx_chat_usuario_assunto ON chat_mensagens (usuario_id, assunto_id, id)');
    $feito[] = 'chat_mensagens';
}
if ($pdo->query("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'cronogramas'")->fetchColumn() === false) {
    $pdo->exec('CREATE TABLE cronogramas (
        usuario_id INTEGER PRIMARY KEY, criado_em INTEGER NOT NULL, inicio TEXT NOT NULL, fim TEXT NOT NULL, config TEXT NOT NULL,
        origem TEXT NOT NULL, rotulo TEXT NULL, resumo TEXT NULL, dicas TEXT NULL, avisos TEXT NULL, estatisticas TEXT NULL, dias TEXT NOT NULL)');
    $feito[] = 'cronogramas';
}
if (!in_array('texto', $colunas('assuntos'), true)) {
    $pdo->exec('ALTER TABLE assuntos ADD COLUMN texto TEXT NULL');
    $feito[] = 'assuntos.texto';
}
if (!in_array('usuario_id', $colunas('progresso'), true)) {
    $pdo->beginTransaction();
    $pdo->exec('CREATE TABLE progresso_novo (
        usuario_id INTEGER NOT NULL DEFAULT 0,
        aula_id INTEGER NOT NULL REFERENCES aulas (id) ON DELETE CASCADE,
        status TEXT NOT NULL CHECK (status IN (\'andamento\', \'concluida\')),
        atualizado_em INTEGER NOT NULL,
        PRIMARY KEY (usuario_id, aula_id))');
    $pdo->exec('INSERT INTO progresso_novo (usuario_id, aula_id, status, atualizado_em) SELECT 0, aula_id, status, atualizado_em FROM progresso');
    $pdo->exec('DROP TABLE progresso');
    $pdo->exec('ALTER TABLE progresso_novo RENAME TO progresso');
    $pdo->commit();
    $feito[] = 'progresso.usuario_id';
}
// tabelas das questões do Enem (D47): só cria o que falta, a partir do próprio arquivo de esquema
$semQuestoes = $pdo->query("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'questoes'")->fetchColumn() === false;
foreach (array_filter(array_map('trim', explode(';', (string) file_get_contents(__DIR__ . '/esquema.sqlite.sql')))) as $comando) {
    $limpo = trim(preg_replace('/^--.*$/m', '', $comando) ?? '');
    if ($limpo !== '' && preg_match('/\b(matriz_habilidades|questoes|respostas_questoes)\b/', $limpo)) {
        $pdo->exec($limpo);                     // todos usam IF NOT EXISTS
    }
}
if ($semQuestoes) {
    $feito[] = 'tabelas de questões';
}
echo $feito === [] ? "Nada a fazer: o banco já está atualizado.\n" : 'Atualizado: ' . implode(', ', $feito) . "\n";
