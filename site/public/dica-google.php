<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** "Agora não": esconde a recomendação de conectar ao Google por alguns dias. Só POST, com token CSRF. */
exigir_post();
iniciar_sessao(true);
csrf_exigir();
$u = usuario_atual();
if ($u === null || $u['papel'] !== 'aluno') {
    redirecionar('entrar.php');
}
db()->prepare('UPDATE usuarios SET dica_google_em = :t WHERE id = :id')->execute([':t' => time(), ':id' => $u['id']]);
redirecionar('painel.php');
