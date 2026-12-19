<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Volta do OpenRouter com um código de uso único; troca por uma chave (só com o verificador PKCE desta sessão) e a guarda CIFRADA. */
iniciar_sessao(true);
$u = usuario_atual();
if ($u === null || $u['papel'] !== 'aluno') {
    redirecionar('entrar.php');
}
$pendente = $_SESSION['openrouter'] ?? null;
unset($_SESSION['openrouter']);                       // vale uma vez só
$falha = static function (string $msg): never {
    flash('erro', $msg);
    redirecionar('conta.php');
};
if (!ia_configurada() || !ia_conta_propria_ativa()) {
    $falha('Esse recurso está desligado neste site.');
}
if (!is_array($pendente) || time() - (int) ($pendente['criado'] ?? 0) > 600 || (int) ($pendente['uid'] ?? -1) !== (int) $u['id']) {
    $falha('A conexão expirou ou não foi iniciada por esta conta. Comece de novo em Minha conta.');
}
$codigo = (string) ($_GET['code'] ?? '');
if (preg_match('/^[A-Za-z0-9._~\-]{8,300}$/', $codigo) !== 1) {
    $falha('Você não autorizou a conexão, ou o retorno veio incompleto.');
}
try {
    [$status, $texto] = http_post_json((string) config('openrouter_keys_url'),
        ['code' => $codigo, 'code_verifier' => (string) $pendente['verificador'], 'code_challenge_method' => 'S256'], [], 15);
} catch (Throwable $e) {
    error_log('[tutor-enem] falha ao trocar o código do OpenRouter: ' . $e->getMessage());
    $falha('Não consegui falar com o OpenRouter agora. Tente de novo.');
}
$j = json_decode($texto, true);
$chave = is_array($j) ? ($j['key'] ?? null) : null;
if ($status !== 200 || !is_string($chave) || strlen($chave) < 16 || strlen($chave) > 400) {
    $falha('O OpenRouter não aceitou a conexão. Tente de novo.');
}
db()->prepare('UPDATE usuarios SET ia_chave = :c, ia_conectada_em = :t WHERE id = :id')
    ->execute([':c' => ia_cifrar($chave), ':t' => time(), ':id' => (int) $u['id']]);
flash('ok', 'Conta do OpenRouter conectada. As suas dúvidas passam a usar a sua conta.');
redirecionar('conta.php');
