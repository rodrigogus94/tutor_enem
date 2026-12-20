<?php
declare(strict_types=1);

/**
 * Carrega as questões do Enem (D47) de `database/questoes.json` para o banco do site (somente linha de comando).
 * O arquivo é gerado por `python scripts/export_site_questoes.py` (junto com as imagens em public/assets/questoes/).
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/carregar-questoes.php [--db=C:/caminho/banco.sqlite] [--arquivo=outro.json]
 *
 * Pode rodar quantas vezes quiser: atualiza o que mudou e NÃO apaga as respostas de ninguém. Sem o arquivo, avisa e termina sem erro
 * (o site funciona sem questões: só some a prática).
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}
$opcoes = getopt('', ['db::', 'arquivo::']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}
require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';

require __DIR__ . '/../app/questoes_carga.php';

{
    $arquivo = (string) ($opcoes['arquivo'] ?? (__DIR__ . '/questoes.json'));
    if (!is_file($arquivo)) {
        echo "Sem questões para carregar ($arquivo não existe). O site segue sem a prática de questões.\n";
        echo "Para gerar: python scripts/export_site_questoes.py\n";
        exit(0);
    }
    $dsn = (string) config('db_dsn');
    if (str_starts_with($dsn, 'sqlite:') && !is_file(substr($dsn, 7))) {
        fwrite(STDERR, 'O banco ainda não existe (' . substr($dsn, 7) . "). Crie com database/instalar.php.\n");
        exit(1);
    }
    $pdo = db();
    try {
        $pdo->query('SELECT 1 FROM questoes LIMIT 1');
    } catch (Throwable) {
        fwrite(STDERR, "O banco ainda não tem as tabelas de questões. Rode antes: php database/migrar.php\n");
        exit(1);
    }
    try {
        [$h, $q] = carregar_questoes($pdo, json_decode((string) file_get_contents($arquivo), true) ?: []);
    } catch (Throwable $e) {
        fwrite(STDERR, 'Falha ao carregar as questões: ' . $e->getMessage() . "\n");
        exit(1);
    }
    echo "Questões carregadas: $q questões e $h habilidades.\n";
}
