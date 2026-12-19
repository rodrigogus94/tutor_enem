<?php
declare(strict_types=1);

/**
 * Troca a senha de um usuário (somente linha de comando). Gera uma senha ALEATÓRIA nova e a mostra uma única vez.
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/trocar-senha.php
 *   php ... database/trocar-senha.php --email=admin@tutor.local
 *   php ... database/trocar-senha.php --db=C:/caminho/teste.sqlite
 *
 * Use quando a senha tiver aparecido onde não devia (conversa, captura de tela) ou for esquecida.
 * Não apaga conteúdo nem progresso. Também zera os bloqueios de tentativas de login.
 */

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}

$opcoes = getopt('', ['db::', 'email::']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}
require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';

$email = mb_strtolower(trim((string) ($opcoes['email'] ?? 'admin@tutor.local')));
$pdo = db();
$st = $pdo->prepare('SELECT id FROM usuarios WHERE email = :e');
$st->execute([':e' => $email]);
$id = $st->fetchColumn();
if ($id === false) {
    fwrite(STDERR, "Não existe usuário com o e-mail $email.\n");
    exit(1);
}
$senha = substr(strtr(base64_encode(random_bytes(18)), '+/=', 'xyz'), 0, 16);
$pdo->prepare('UPDATE usuarios SET senha_hash = :h WHERE id = :id')
    ->execute([':h' => password_hash($senha, PASSWORD_DEFAULT), ':id' => $id]);
$pdo->exec('DELETE FROM login_tentativas');

echo "Senha trocada para $email. Anote agora (não será mostrada de novo):\n";
echo "  senha: $senha\n";
