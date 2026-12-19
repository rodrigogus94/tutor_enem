<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/**
 * "Usar a minha conta": começa a conexão com o OpenRouter (OAuth com PKCE). A pessoa entra na conta dela no OpenRouter,
 * autoriza, e o site recebe uma chave que ela controla (ela pode revogá-la lá). O site nunca vê a senha do OpenRouter.
 */
exigir_post();
iniciar_sessao(true);
csrf_exigir();
$u = usuario_atual();
if ($u === null || $u['papel'] !== 'aluno') {
    redirecionar('entrar.php');
}
if (!ia_configurada() || !ia_conta_propria_ativa()) {
    http_response_code(404);
    exit('Recurso desligado neste site.');
}
$verificador = base64url(random_bytes(48));
$_SESSION['openrouter'] = ['verificador' => $verificador, 'criado' => time(), 'uid' => (int) $u['id']];
$q = http_build_query([
    'callback_url' => ia_retorno_url(),
    'code_challenge' => base64url(hash('sha256', $verificador, true)),
    'code_challenge_method' => 'S256',
], '', '&', PHP_QUERY_RFC3986);
header('Cache-Control: no-store');
header('Location: ' . config('openrouter_auth_url') . '?' . $q, true, 303);
exit;
