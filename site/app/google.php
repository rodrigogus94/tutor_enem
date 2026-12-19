<?php
declare(strict_types=1);

require_once __DIR__ . '/auth.php';

/**
 * Login com o Google (OpenID Connect, fluxo "authorization code" com PKCE).
 *
 * O que o site guarda de quem entra: o identificador do Google (sub), o nome e o e-mail. Nenhum token do Google é
 * guardado, e só se pede o escopo "openid email profile" (nada de Agenda, Drive ou contatos).
 *
 * Segurança:
 *  - `state` (contra CSRF no retorno), `nonce` (contra repetição do token) e PKCE (contra roubo do código).
 *  - O id_token vem DIRETO do endereço de troca do Google, por HTTPS com certificado verificado (OpenID Connect Core,
 *    seção 3.1.3.7, item 6): por isso a assinatura não precisa ser conferida de novo. As reivindicações (emissor,
 *    público, validade, nonce, e-mail verificado) são conferidas aqui.
 *  - Quem entra pelo Google é sempre "aluno". Nunca vira administrador, e um e-mail que já é de administrador é recusado.
 */

function google_ativo(): bool
{
    return trim((string) config('google_client_id')) !== '' && trim((string) config('google_client_secret')) !== '';
}

/** Endereço para onde o Google devolve a pessoa. Precisa ser IGUAL ao cadastrado no Google Cloud. */
function google_redirect_uri(): string
{
    $fixo = trim((string) config('google_redirect_uri'));
    if ($fixo !== '') {
        return $fixo;
    }
    // Sem configuração: só em teste local (127.0.0.1 ou localhost); nunca confia no Host recebido em outro lugar.
    $host = (string) ($_SERVER['HTTP_HOST'] ?? '127.0.0.1:8090');
    if (preg_match('/^(127\.0\.0\.1|localhost)(:\d{2,5})?$/', $host) !== 1) {
        $host = '127.0.0.1:8090';
    }
    return 'http://' . $host . u('google-callback.php');
}

function base64url(string $bin): string
{
    return rtrim(strtr(base64_encode($bin), '+/', '-_'), '=');
}

/** Cria state, nonce e PKCE, guarda na sessão e leva a pessoa para a tela de login do Google. */
function google_iniciar(): never
{
    iniciar_sessao(true);
    $state = bin2hex(random_bytes(24));
    $nonce = bin2hex(random_bytes(24));
    $verificador = base64url(random_bytes(48));
    // Se quem pede já está logado com e-mail e senha, o Google será LIGADO a esta conta (e não criará outra).
    $atual = usuario_atual();
    $ligar = ($atual !== null && $atual['papel'] === 'aluno' && empty($atual['google_sub'])) ? (int) $atual['id'] : 0;
    $_SESSION['google'] = ['state' => $state, 'nonce' => $nonce, 'verificador' => $verificador, 'criado' => time(), 'ligar' => $ligar];
    $q = http_build_query([
        'response_type' => 'code',
        'client_id' => (string) config('google_client_id'),
        'redirect_uri' => google_redirect_uri(),
        'scope' => 'openid email profile',
        'state' => $state,
        'nonce' => $nonce,
        'code_challenge' => base64url(hash('sha256', $verificador, true)),
        'code_challenge_method' => 'S256',
        'prompt' => 'select_account',
    ], '', '&', PHP_QUERY_RFC3986);
    header('Cache-Control: no-store');
    header('Location: ' . config('google_auth_url') . '?' . $q, true, 303);
    exit;
}

/** Arquivo de certificados para o HTTPS: configurado, do php.ini, ou um bundle conhecido (Git no Windows, Linux). */
function ca_bundle(): ?string
{
    $candidatos = [
        (string) config('ca_bundle'),
        (string) ini_get('curl.cainfo'),
        (string) ini_get('openssl.cafile'),
        'C:/Program Files/Git/mingw64/etc/ssl/certs/ca-bundle.crt',
        'C:/Program Files/Git/usr/ssl/certs/ca-bundle.crt',
        '/etc/ssl/certs/ca-certificates.crt',
        '/etc/pki/tls/certs/ca-bundle.crt',
    ];
    foreach ($candidatos as $c) {
        if ($c !== '' && is_file($c)) {
            return $c;
        }
    }
    return null;
}

/** POST de formulário, com verificação de certificado ligada. Retorna [status HTTP, corpo] ou lança exceção. */
function http_post_form(string $url, array $campos): array
{
    $ch = curl_init($url);
    $opcoes = [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => http_build_query($campos, '', '&'),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 12,
        CURLOPT_CONNECTTIMEOUT => 6,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_PROTOCOLS => CURLPROTO_HTTPS | CURLPROTO_HTTP,
        CURLOPT_MAXFILESIZE => 200000,
        CURLOPT_HTTPHEADER => ['Accept: application/json'],
    ];
    $ca = ca_bundle();
    if ($ca !== null) {
        $opcoes[CURLOPT_CAINFO] = $ca;
    }
    curl_setopt_array($ch, $opcoes);
    $corpo = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $erro = curl_error($ch);
    curl_close($ch);
    if ($corpo === false) {
        throw new RuntimeException('Falha ao falar com o Google: ' . $erro);
    }
    return [$status, (string) $corpo];
}

/** Troca o código pelo id_token. */
function google_trocar_codigo(string $codigo, string $verificador): string
{
    [$status, $corpo] = http_post_form((string) config('google_token_url'), [
        'grant_type' => 'authorization_code',
        'code' => $codigo,
        'redirect_uri' => google_redirect_uri(),
        'client_id' => (string) config('google_client_id'),
        'client_secret' => (string) config('google_client_secret'),
        'code_verifier' => $verificador,
    ]);
    $json = json_decode($corpo, true);
    if ($status !== 200 || !is_array($json) || empty($json['id_token']) || !is_string($json['id_token'])) {
        throw new RuntimeException('O Google recusou o código (HTTP ' . $status . ').');
    }
    return $json['id_token'];
}

/**
 * Confere as reivindicações do id_token. Retorna as reivindicações úteis ou uma string com o motivo da recusa.
 * @return array{sub:string, email:string, nome:string}|string
 */
function google_validar_id_token(string $jwt, string $nonceEsperado, ?int $agora = null): array|string
{
    $agora ??= time();
    $partes = explode('.', $jwt);
    if (count($partes) !== 3) {
        return 'token malformado';
    }
    $payload = json_decode((string) base64_decode(strtr($partes[1], '-_', '+/'), true), true);
    if (!is_array($payload)) {
        return 'token ilegível';
    }
    $iss = (string) ($payload['iss'] ?? '');
    $emissor = (string) config('google_issuer');
    if (!hash_equals($emissor, $iss) && !($emissor === 'https://accounts.google.com' && $iss === 'accounts.google.com')) {
        return 'emissor inesperado';
    }
    $aud = $payload['aud'] ?? null;
    $audOk = is_array($aud) ? in_array((string) config('google_client_id'), $aud, true) : hash_equals((string) config('google_client_id'), (string) $aud);
    if (!$audOk) {
        return 'o token não é para este aplicativo';
    }
    if (!isset($payload['exp']) || (int) $payload['exp'] < $agora - 60) {
        return 'token expirado';
    }
    if (isset($payload['iat']) && (int) $payload['iat'] > $agora + 300) {
        return 'token com data no futuro';
    }
    if (!isset($payload['nonce']) || !hash_equals($nonceEsperado, (string) $payload['nonce'])) {
        return 'nonce não confere';
    }
    $sub = (string) ($payload['sub'] ?? '');
    $email = mb_strtolower(trim((string) ($payload['email'] ?? '')));
    if ($sub === '' || strlen($sub) > 64 || filter_var($email, FILTER_VALIDATE_EMAIL) === false || strlen($email) > 254) {
        return 'token sem identificador ou e-mail válido';
    }
    if (($payload['email_verified'] ?? false) !== true && ($payload['email_verified'] ?? '') !== 'true') {
        return 'o Google não confirmou este e-mail';
    }
    $nome = trim((string) ($payload['name'] ?? ''));
    if ($nome === '') {
        $nome = (string) strstr($email, '@', true);
    }
    return ['sub' => $sub, 'email' => $email, 'nome' => mb_substr($nome, 0, 120)];
}

/**
 * Acha ou cria o aluno do Google. Retorna a linha do usuário ou uma string com o motivo da recusa.
 * @return array|string
 */
function google_usuario(array $c): array|string
{
    $pdo = db();
    $st = $pdo->prepare('SELECT * FROM usuarios WHERE google_sub = :s');
    $st->execute([':s' => $c['sub']]);
    $u = $st->fetch();
    if (!$u) {
        $st = $pdo->prepare('SELECT * FROM usuarios WHERE email = :e');
        $st->execute([':e' => $c['email']]);
        $existente = $st->fetch();
        if ($existente) {
            if ($existente['papel'] === 'admin' || !empty($existente['google_sub'])) {
                return 'este e-mail pertence a uma conta de administração; use o login de administração';
            }
            // Conta criada com e-mail e senha (e-mail NUNCA confirmado) e agora a pessoa dona do e-mail entra pelo Google:
            // a conta passa a ser dela e a senha antiga é invalidada. Evita que alguém que cadastrou o e-mail de outra pessoa
            // continue com acesso depois de ela chegar.
            $pdo->prepare('UPDATE usuarios SET google_sub = :s, email_verificado = 1, senha_hash = :h WHERE id = :id')
                ->execute([':s' => $c['sub'], ':h' => password_hash(bin2hex(random_bytes(32)), PASSWORD_DEFAULT), ':id' => $existente['id']]);
            $existente['google_sub'] = $c['sub'];
            $existente['email_verificado'] = 1;
            $u = $existente;
        } else {
            $pdo->prepare('INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, google_sub, email_verificado)
                           VALUES (:n, :e, :h, :p, 1, :c, :s, 1)')
                ->execute([':n' => $c['nome'], ':e' => $c['email'],
                           ':h' => password_hash(bin2hex(random_bytes(32)), PASSWORD_DEFAULT),   // ninguém conhece: só entra pelo Google
                           ':p' => 'aluno', ':c' => time(), ':s' => $c['sub']]);
            $st = $pdo->prepare('SELECT * FROM usuarios WHERE id = :id');
            $st->execute([':id' => (int) $pdo->lastInsertId()]);
            $u = $st->fetch();
        }
    }
    if ((int) $u['ativo'] !== 1) {
        return 'esta conta está desativada';
    }
    if ($u['papel'] === 'admin') {
        return 'conta de administração não entra pelo Google';
    }
    // mantém o nome em dia (a pessoa pode ter mudado no Google); o e-mail não muda aqui para não "tomar" outra conta
    if ($u['nome'] !== $c['nome']) {
        $pdo->prepare('UPDATE usuarios SET nome = :n WHERE id = :id')->execute([':n' => $c['nome'], ':id' => $u['id']]);
        $u['nome'] = $c['nome'];
    }
    return $u;
}

/** Abre a sessão do usuário (novo ID de sessão: evita fixação). */
function google_abrir_sessao(array $u): void
{
    session_regenerate_id(true);
    $_SESSION['usuario_id'] = (int) $u['id'];
    $_SESSION['csrf'] = bin2hex(random_bytes(32));
    unset($_SESSION['google']);
}

/**
 * Liga o Google a uma conta de e-mail e senha que a pessoa já está usando (sem perder o progresso).
 * Só liga se o e-mail do Google for o MESMO da conta: assim o Google passa a confirmar que o e-mail é dela.
 * Retorna true ou uma string com o motivo da recusa.
 */
function google_ligar_conta(array $u, array $c): bool|string
{
    if ($u['papel'] !== 'aluno' || !empty($u['google_sub'])) {
        return 'esta conta não pode ser conectada ao Google';
    }
    if (!hash_equals(mb_strtolower((string) $u['email']), $c['email'])) {
        return 'o e-mail da sua conta do Google (' . $c['email'] . ') é diferente do e-mail desta conta (' . $u['email']
             . '). Para conectar, use uma conta do Google com o mesmo e-mail';
    }
    $pdo = db();
    $st = $pdo->prepare('SELECT 1 FROM usuarios WHERE google_sub = :s');
    $st->execute([':s' => $c['sub']]);
    if ($st->fetchColumn()) {
        return 'esta conta do Google já está ligada a outra conta do site';
    }
    $pdo->prepare('UPDATE usuarios SET google_sub = :s, email_verificado = 1 WHERE id = :id')->execute([':s' => $c['sub'], ':id' => $u['id']]);
    return true;
}
