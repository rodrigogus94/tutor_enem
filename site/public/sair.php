<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/**
 * Sair da conta (aluno ou administrador). Fica na raiz do site, e não em /admin, porque a pasta /admin tem senha no servidor:
 * se o "Sair" do aluno apontasse para lá, ele cairia no pedido de senha da administração.
 */
iniciar_sessao(true);
exigir_post();
csrf_exigir();
$eraAdmin = eh_admin();
encerrar_sessao();
header('Location: ' . u($eraAdmin ? 'admin/login.php' : 'index.php'), true, 303);
exit;
