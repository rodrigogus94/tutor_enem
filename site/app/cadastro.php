<?php
declare(strict_types=1);

require_once __DIR__ . '/auth.php';

/**
 * Cadastro e entrada de alunos com e-mail e senha (além do login com o Google).
 *
 * Decisões:
 *  - O e-mail NÃO é confirmado (não há servidor de e-mail garantido). Por isso essas contas ficam com `email_verificado = 0`,
 *    nunca recebem e-mail do site e, se a pessoa dona daquele e-mail entrar depois pelo Google, a conta é dela
 *    (a senha antiga é invalidada). Isso impede o "sequestro prévio" de e-mails de terceiros.
 *  - Senha de 8 a 72 caracteres (o bcrypt só usa os 72 primeiros bytes), guardada só como hash.
 *  - Limite de criações de conta por IP, usando a mesma tabela dos bloqueios de login.
 *  - Não existe "esqueci a senha": exigiria enviar e-mail.
 */

const SENHA_MIN = 8;
const SENHA_MAX_BYTES = 72;
const CADASTROS_POR_JANELA = 6;

function cadastro_ativo(): bool
{
    return (bool) config('cadastro_senha', true);
}

/** O site oferece alguma forma de entrar (Google ou e-mail e senha)? */
function contas_ativas(): bool
{
    return cadastro_ativo() || google_ativo();
}

/** Mensagem de erro da senha, ou null se estiver boa. */
function senha_invalida(string $senha, string $email = ''): ?string
{
    if (strlen($senha) < SENHA_MIN) {
        return 'A senha precisa ter pelo menos ' . SENHA_MIN . ' caracteres.';
    }
    if (strlen($senha) > SENHA_MAX_BYTES) {
        return 'A senha pode ter no máximo ' . SENHA_MAX_BYTES . ' caracteres.';
    }
    if (preg_match('/[\x00-\x1f\x7f]/', $senha) === 1 || !mb_check_encoding($senha, 'UTF-8')) {
        return 'A senha tem caracteres que não são aceitos.';
    }
    $baixa = mb_strtolower($senha);
    $email = mb_strtolower(trim($email));
    $local = (string) strstr($email, '@', true);
    if ($email !== '' && ($baixa === $email || ($local !== '' && $baixa === $local))) {
        return 'A senha não pode ser igual ao seu e-mail.';
    }
    static $comuns = ['12345678', '123456789', '1234567890', '123123123', '12341234', '87654321', '11111111', '00000000', 'password',
        'password1', 'senha123', 'senha1234', 'senhasenha', 'qwertyui', 'qwerty123', 'abc12345', 'abcd1234', 'iloveyou', 'admin123',
        'teste123', 'mudar123', 'brasil123', 'enem2026', 'tutorenem', 'estudar123'];
    if (in_array($baixa, $comuns, true) || count(array_unique(mb_str_split($baixa))) === 1) {
        return 'Essa senha é muito comum. Escolha outra, mais difícil de adivinhar.';
    }
    return null;
}

function email_normalizado(string $email): string
{
    return mb_strtolower(trim($email));
}

function email_valido(string $email): bool
{
    return $email !== '' && strlen($email) <= 254 && filter_var($email, FILTER_VALIDATE_EMAIL) !== false;
}

function cadastro_chave_ip(): string
{
    return hash('sha256', 'cad|' . ($_SERVER['REMOTE_ADDR'] ?? 'desconhecido'));
}

/** Ainda cabe criar conta a partir deste IP agora? */
function cadastro_dentro_do_limite(): bool
{
    $desde = time() - (int) config('login_janela_seg');
    return contar_tentativas(db(), cadastro_chave_ip(), $desde) < CADASTROS_POR_JANELA;
}

/**
 * Cria a conta de aluno. Retorna a linha do usuário ou o código do problema:
 * 'email_em_uso' (a conta já existe) ou 'limite'.
 * @return array|string
 */
function cadastro_criar(string $email, string $senha, string $nome): array|string
{
    $pdo = db();
    if (!cadastro_dentro_do_limite()) {
        return 'limite';
    }
    registrar_falha($pdo, cadastro_chave_ip());   // cada tentativa de criar conta conta para o limite
    $st = $pdo->prepare('SELECT 1 FROM usuarios WHERE email = :e');
    $st->execute([':e' => $email]);
    if ($st->fetchColumn()) {
        return 'email_em_uso';
    }
    $nome = trim($nome) !== '' ? trim($nome) : (string) strstr($email, '@', true);
    try {
        $pdo->prepare("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, email_verificado)
                       VALUES (:n, :e, :h, 'aluno', 1, :c, 0)")
            ->execute([':n' => mb_substr($nome, 0, 120), ':e' => $email, ':h' => password_hash($senha, PASSWORD_DEFAULT), ':c' => time()]);
    } catch (PDOException $e) {
        return 'email_em_uso';   // outra requisição criou o mesmo e-mail ao mesmo tempo (UNIQUE do banco)
    }
    $st = $pdo->prepare('SELECT * FROM usuarios WHERE id = :id');
    $st->execute([':id' => (int) $pdo->lastInsertId()]);
    return $st->fetch();
}

const DICA_GOOGLE_DIAS = 14;

/** Mostrar a recomendação de conectar ao Google? Só para conta de e-mail e senha, e não a cada visita. */
function dica_google_visivel(?array $u): bool
{
    if ($u === null || !google_ativo() || $u['papel'] !== 'aluno' || !empty($u['google_sub'])) {
        return false;
    }
    $quando = $u['dica_google_em'] ?? null;
    return $quando === null || (time() - (int) $quando) > DICA_GOOGLE_DIAS * 86400;
}
