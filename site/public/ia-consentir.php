<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/ia.php';

/** Registra (ou retira) o consentimento para enviar as dúvidas ao provedor de IA. Só POST, com token CSRF. */
exigir_post();
iniciar_sessao(true);
if (!ia_configurada()) {
    ia_json(['ok' => false, 'erro' => 'O chat de dúvidas não está ligado neste site.'], 503);
}
ia_csrf_json();
if (ia_usuario_id() === null) {
    ia_json(['ok' => false, 'erro' => 'Entre na sua conta para usar o chat.', 'precisa_entrar' => true], 401);
}
ia_consentir(($_POST['aceito'] ?? '') === '1');
ia_json(['ok' => true, 'consentiu' => ia_consentiu()]);
