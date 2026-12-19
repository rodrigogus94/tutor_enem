<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

iniciar_sessao(true);
exigir_post();
csrf_exigir();
$eraAdmin = eh_admin();
encerrar_sessao();
header('Location: ' . u($eraAdmin ? 'admin/login.php' : 'index.php'), true, 303);
exit;
