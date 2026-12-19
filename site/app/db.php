<?php
declare(strict_types=1);

require_once __DIR__ . '/config.php';

/** Conexão PDO única. Erros viram exceções; consultas sempre preparadas. */
function db(): PDO
{
    static $pdo = null;
    if ($pdo instanceof PDO) {
        return $pdo;
    }
    $dsn = (string) config('db_dsn');
    $pdo = new PDO($dsn, config('db_user'), config('db_pass'), [
        PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES   => false,
    ]);
    if (str_starts_with($dsn, 'sqlite:')) {
        $pdo->exec('PRAGMA foreign_keys = ON');
        // O LIKE do SQLite só ignora maiúsculas ASCII. Esta função tira acentos para a busca (no MySQL, a collation já faz isso).
        $pdo->sqliteCreateFunction('norm', 'normalizar_texto', 1);
    }
    return $pdo;
}

/** Minúsculas e sem acentos (pt-BR), para comparar textos na busca. */
function normalizar_texto(?string $texto): string
{
    static $de = ['á','à','â','ã','ä','é','è','ê','ë','í','ì','î','ï','ó','ò','ô','õ','ö','ú','ù','û','ü','ç','ñ'];
    static $para = ['a','a','a','a','a','e','e','e','e','i','i','i','i','o','o','o','o','o','u','u','u','u','c','n'];
    return str_replace($de, $para, mb_strtolower((string) $texto, 'UTF-8'));
}

/** Expressão SQL que compara sem acento: usa a função `norm` no SQLite e a própria coluna no MySQL. */
function sql_normalizado(string $coluna): string
{
    return str_starts_with((string) config('db_dsn'), 'sqlite:') ? "norm($coluna)" : $coluna;
}

/** Escapa % _ ! para usar em LIKE ... ESCAPE '!' (portável entre SQLite e MySQL). */
function like_escapar(string $texto): string
{
    return str_replace(['!', '%', '_'], ['!!', '!%', '!_'], $texto);
}
