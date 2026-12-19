<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/**
 * Volta do Google. Confere o state (anti-CSRF), troca o código (com o verificador PKCE), valida o token e abre a sessão.
 * Qualquer problema mostra uma mensagem simples e não revela detalhes técnicos.
 */
function google_falhou(string $mensagem, int $status = 400): never
{
    http_response_code($status);
    abrir_simples('Não foi possível entrar');
    echo '<h1>Não foi possível entrar</h1><div class="aviso aviso--erro" role="alert"><p>' . h($mensagem) . '</p></div>'
       . '<p><a class="btn" href="' . h(u('index.php')) . '">Voltar ao início</a> '
       . (google_ativo() ? '<a class="btn btn--secundario" href="' . h(u('entrar.php')) . '">Tentar de novo</a>' : '') . '</p>';
    fechar_simples();
    exit;
}

iniciar_sessao(true);
header('Cache-Control: no-store');
if (!google_ativo()) {
    google_falhou('O login com o Google não está configurado.', 404);
}
$guardado = $_SESSION['google'] ?? null;
unset($_SESSION['google']);   // uso único: um state serve para uma tentativa só

if (isset($_GET['error'])) {
    google_falhou('O acesso foi cancelado ou negado no Google.');
}
$state = $_GET['state'] ?? '';
$codigo = $_GET['code'] ?? '';
if (!is_array($guardado) || !is_string($state) || !is_string($codigo) || $codigo === '' || strlen($codigo) > 2048
    || !hash_equals((string) $guardado['state'], $state) || time() - (int) $guardado['criado'] > 600) {
    google_falhou('A tentativa de entrada expirou ou não confere. Comece de novo.');
}

try {
    $idToken = google_trocar_codigo($codigo, (string) $guardado['verificador']);
} catch (Throwable $e) {
    error_log('[tutor-enem] google: ' . $e->getMessage());
    google_falhou('Não consegui concluir a entrada com o Google. Tente de novo em instantes.', 502);
}
$claims = google_validar_id_token($idToken, (string) $guardado['nonce']);
if (is_string($claims)) {
    error_log('[tutor-enem] google: id_token recusado: ' . $claims);
    google_falhou('O Google devolveu uma resposta que não pude aceitar (' . $claims . ').');
}
$ligar = (int) ($guardado['ligar'] ?? 0);
if ($ligar > 0) {
    $atual = usuario_atual();
    if ($atual === null || (int) $atual['id'] !== $ligar) {
        google_falhou('A sua sessão mudou durante a conexão com o Google. Entre de novo e tente outra vez.');
    }
    $r = google_ligar_conta($atual, $claims);
    if ($r !== true) {
        google_falhou('Não foi possível conectar: ' . $r . '.', 409);
    }
    flash('ok', 'Pronto! A sua conta agora está conectada ao Google. O seu progresso foi mantido.');
    redirecionar('conta.php');
}
$usuario = google_usuario($claims);
if (is_string($usuario)) {
    google_falhou('Esta conta não pode entrar: ' . $usuario . '.', 403);
}
google_abrir_sessao($usuario);
flash('ok', 'Você entrou como ' . $usuario['nome'] . '.');
redirecionar('painel.php');
