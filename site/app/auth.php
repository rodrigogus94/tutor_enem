<?php
declare(strict_types=1);

require_once __DIR__ . '/config.php';
require_once __DIR__ . '/db.php';

const COOKIE_SESSAO = 'tutor_sessao';

/* ------------------------------------------------------------------ sessão */

/**
 * Inicia a sessão. Por padrão só inicia se o visitante já tem o cookie de sessão
 * (visitantes anônimos não ganham sessão). Páginas de login e admin usam $forcar = true.
 * Deve ser chamada ANTES de qualquer saída HTML.
 */
function iniciar_sessao(bool $forcar = false): void
{
    if (session_status() === PHP_SESSION_ACTIVE) {
        return;
    }
    if (!$forcar && !isset($_COOKIE[COOKIE_SESSAO])) {
        return;
    }
    $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') || (bool) config('forcar_https');
    ini_set('session.use_strict_mode', '1');
    ini_set('session.use_only_cookies', '1');
    ini_set('session.use_trans_sid', '0');
    session_name(COOKIE_SESSAO);
    session_set_cookie_params([
        'lifetime' => 0,
        'path'     => '/',
        'secure'   => $https,
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    session_start();

    $agora = time();
    $ultima = (int) ($_SESSION['ultima_atividade'] ?? $agora);
    if ($agora - $ultima > (int) config('sessao_ociosa_seg')) {
        $_SESSION = [];
        session_regenerate_id(true);
    }
    $_SESSION['ultima_atividade'] = $agora;
}

function encerrar_sessao(): void
{
    if (session_status() !== PHP_SESSION_ACTIVE) {
        return;
    }
    $_SESSION = [];
    $p = session_get_cookie_params();
    setcookie(COOKIE_SESSAO, '', [
        'expires'  => time() - 3600,
        'path'     => $p['path'],
        'secure'   => (bool) $p['secure'],
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    session_destroy();
}

/** Usuário logado (consulta o banco a cada requisição, então desativar um usuário vale na hora). */
function usuario_atual(): ?array
{
    static $cache = [];
    if (session_status() !== PHP_SESSION_ACTIVE || empty($_SESSION['usuario_id'])) {
        return null;
    }
    $id = (int) $_SESSION['usuario_id'];
    if (!array_key_exists($id, $cache)) {
        $st = db()->prepare('SELECT id, nome, email, papel, google_sub, lembretes, email_verificado, dica_google_em FROM usuarios WHERE id = :id AND ativo = 1');
        $st->execute([':id' => $id]);
        $cache[$id] = $st->fetch() ?: null;
    }
    return $cache[$id];
}

function eh_admin(): bool
{
    $u = usuario_atual();
    return $u !== null && $u['papel'] === 'admin';
}

/* ------------------------------------------------------------ redirecionar */

function redirecionar(string $caminhoDoSite): never
{
    header('Location: ' . u($caminhoDoSite), true, 303);
    exit;
}

/** Aceita apenas caminhos internos da área admin (evita "open redirect"). */
function destino_seguro(?string $next): ?string
{
    if ($next === null || $next === '') {
        return null;
    }
    $prefixo = u('admin/');
    if (!str_starts_with($next, $prefixo) || str_contains(substr($next, 1), '//') || str_contains($next, '\\')) {
        return null;
    }
    if (preg_match('#^[A-Za-z0-9/_\-.?=&%]+$#', $next) !== 1) {
        return null;
    }
    return $next;
}

/** Exige administrador logado. Redireciona para o login ou responde 403. */
function exigir_admin(): array
{
    iniciar_sessao(true);
    $u = usuario_atual();
    if ($u === null) {
        $volta = destino_seguro($_SERVER['REQUEST_URI'] ?? '');
        header('Location: ' . u('admin/login.php') . ($volta ? '?next=' . rawurlencode($volta) : ''), true, 303);
        exit;
    }
    if ($u['papel'] !== 'admin') {
        http_response_code(403);
        echo '<!doctype html><meta charset="utf-8"><title>Acesso negado</title><p>Você não tem permissão para acessar esta página.</p>';
        exit;
    }
    return $u;
}

/* -------------------------------------------------------------------- CSRF */

function csrf_token(): string
{
    if (session_status() !== PHP_SESSION_ACTIVE) {
        throw new LogicException('A sessão precisa estar iniciada antes de gerar o token CSRF.');
    }
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(32));
    }
    return (string) $_SESSION['csrf'];
}

function csrf_campo(): string
{
    return '<input type="hidden" name="_csrf" value="' . htmlspecialchars(csrf_token(), ENT_QUOTES, 'UTF-8') . '">';
}

/** Em POST: confere o token. Se faltar ou for inválido, responde 403 e encerra. */
function csrf_exigir(): void
{
    $enviado = (string) ($_POST['_csrf'] ?? '');
    $esperado = (string) ($_SESSION['csrf'] ?? '');
    if ($esperado === '' || $enviado === '' || !hash_equals($esperado, $enviado)) {
        http_response_code(403);
        echo '<!doctype html><meta charset="utf-8"><title>Pedido inválido</title>'
           . '<p>Pedido inválido ou expirado. Volte, recarregue a página e tente de novo.</p>';
        exit;
    }
}

function exigir_post(): void
{
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        http_response_code(405);
        header('Allow: POST');
        exit('Método não permitido.');
    }
}

/* ------------------------------------------------------------------- flash */

function flash(string $tipo, string $mensagem): void
{
    $_SESSION['flash'][] = ['tipo' => $tipo, 'msg' => $mensagem];
}

/** HTML das mensagens pendentes (e limpa). Seguro: tudo escapado. */
function flash_html(): string
{
    if (session_status() !== PHP_SESSION_ACTIVE || empty($_SESSION['flash'])) {
        return '';
    }
    $html = '';
    foreach ($_SESSION['flash'] as $f) {
        $classe = $f['tipo'] === 'erro' ? 'aviso--erro' : 'aviso--sucesso';
        $papel = $f['tipo'] === 'erro' ? 'alert' : 'status';
        $html .= '<div class="aviso ' . $classe . ' flash" role="' . $papel . '"><p>'
              . htmlspecialchars((string) $f['msg'], ENT_QUOTES, 'UTF-8') . '</p></div>';
    }
    unset($_SESSION['flash']);
    return $html;
}

/* ------------------------------------------------------------------- login */

/**
 * Hash fixo de uma senha que ninguém conhece, usado quando o e-mail não existe. Tem de ser uma constante: se fosse
 * gerado a cada pedido (o PHP não guarda `static` entre pedidos), o login com e-mail inexistente demoraria quase o dobro
 * e daria para descobrir quais e-mails existem. O custo é o mesmo dos hashes reais (PASSWORD_DEFAULT).
 */
function senha_falsa(): string
{
    return '$2y$10$oK5E3.gLZ3fzvUiQPdshXuWoozlKBipK93.hCWpBVJM1mCgRXtE3W';
}

function contar_tentativas(PDO $pdo, string $chave, int $desde): int
{
    $st = $pdo->prepare('SELECT COUNT(*) FROM login_tentativas WHERE chave = :c AND criado_em >= :d');
    $st->execute([':c' => $chave, ':d' => $desde]);
    return (int) $st->fetchColumn();
}

function registrar_falha(PDO $pdo, string ...$chaves): void
{
    $st = $pdo->prepare('INSERT INTO login_tentativas (chave, criado_em) VALUES (:c, :t)');
    foreach ($chaves as $c) {
        $st->execute([':c' => $c, ':t' => time()]);
    }
}

/**
 * Tenta autenticar. Retorna ['ok' => bool, 'mensagem' => string].
 * - Mensagem de erro sempre genérica (não revela se o e-mail existe).
 * - Limite de tentativas por e-mail e por IP.
 * - Gera novo ID de sessão ao entrar (evita fixação de sessão).
 */
function tentar_login(string $email, string $senha, ?string $papel = null): array
{
    $generico = 'E-mail ou senha incorretos.';
    $email = mb_strtolower(trim($email));
    if ($email === '' || $senha === '' || mb_strlen($email) > 254 || strlen($senha) > 1024) {
        return ['ok' => false, 'mensagem' => $generico];
    }

    $pdo = db();
    $max = (int) config('login_max_tentativas');
    $desde = time() - (int) config('login_janela_seg');
    $ip = $_SERVER['REMOTE_ADDR'] ?? 'desconhecido';
    $chaveEmail = hash('sha256', 'email|' . $email);
    $chaveIp = hash('sha256', 'ip|' . $ip);
    $chaveDupla = hash('sha256', 'email+ip|' . $email . '|' . $ip);

    // Limites: 5 por (e-mail + IP), 20 por e-mail (de qualquer IP) e 20 por IP. Assim, quem erra a senha não é
    // travado por um desconhecido digitando o e-mail dele de outro lugar com facilidade, e ainda há teto por e-mail.
    $pdo->prepare('DELETE FROM login_tentativas WHERE criado_em < :d')->execute([':d' => $desde]);
    if (contar_tentativas($pdo, $chaveDupla, $desde) >= $max
        || contar_tentativas($pdo, $chaveEmail, $desde) >= $max * 4
        || contar_tentativas($pdo, $chaveIp, $desde) >= $max * 4) {
        return ['ok' => false, 'bloqueado' => true, 'mensagem' => 'Muitas tentativas. Aguarde alguns minutos e tente novamente.'];
    }

    $st = $pdo->prepare('SELECT id, senha_hash, papel FROM usuarios WHERE email = :e AND ativo = 1');
    $st->execute([':e' => $email]);
    $usuario = $st->fetch();

    // password_verify roda sempre (com hash falso se o e-mail não existe) para igualar o tempo de resposta.
    $confere = password_verify($senha, $usuario['senha_hash'] ?? senha_falsa());
    if (!$usuario || !$confere || ($papel !== null && $usuario['papel'] !== $papel)) {   // papel errado = mesma resposta de senha errada
        registrar_falha($pdo, $chaveEmail, $chaveIp, $chaveDupla);
        return ['ok' => false, 'mensagem' => $generico];
    }

    $pdo->prepare('DELETE FROM login_tentativas WHERE chave = :c')->execute([':c' => $chaveDupla]);
    if (password_needs_rehash($usuario['senha_hash'], PASSWORD_DEFAULT)) {
        $pdo->prepare('UPDATE usuarios SET senha_hash = :h WHERE id = :id')
            ->execute([':h' => password_hash($senha, PASSWORD_DEFAULT), ':id' => $usuario['id']]);
    }
    session_regenerate_id(true);
    $_SESSION['usuario_id'] = (int) $usuario['id'];
    $_SESSION['csrf'] = bin2hex(random_bytes(32));
    return ['ok' => true, 'mensagem' => ''];
}
