<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/ia.php';

/** "Ajudou / não ajudou" numa resposta do chat. A resposta reprovada duas vezes deixa de ser reaproveitada. */
exigir_post();
iniciar_sessao(true);
if (!ia_configurada()) {
    ia_json(['ok' => false, 'erro' => 'O chat de dúvidas não está ligado neste site.'], 503);
}
ia_csrf_json();
$uid = ia_usuario_id();
if ($uid === null) {
    ia_json(['ok' => false, 'erro' => 'Entre na sua conta.'], 401);
}
$util = (int) ($_POST['util'] ?? 0);
if ($util !== 1 && $util !== -1) {
    ia_json(['ok' => false, 'erro' => 'Valor inválido.'], 422);
}
$st = db()->prepare('SELECT id, area, resposta_id, origem FROM chat_mensagens WHERE id = :id AND usuario_id = :u');
$st->execute([':id' => (int) ($_POST['mensagem_id'] ?? 0), ':u' => $uid]);
$m = $st->fetch();
if (!$m) {
    ia_json(['ok' => false, 'erro' => 'Mensagem não encontrada.'], 404);
}
db()->prepare('UPDATE chat_mensagens SET util = :v WHERE id = :id')->execute([':v' => $util, ':id' => (int) $m['id']]);
if ($m['resposta_id'] !== null && $m['origem'] !== 'trechos') {
    ia_chamar('/ai/util', ['area' => (string) $m['area'], 'id' => (int) $m['resposta_id'], 'util' => $util > 0]);
}
ia_json(['ok' => true]);
