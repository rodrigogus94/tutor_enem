<?php
declare(strict_types=1);

require_once __DIR__ . '/config.php';
require_once __DIR__ . '/db.php';
require_once __DIR__ . '/auth.php';
require_once __DIR__ . '/google.php';

/**
 * Chat de dúvidas por assunto (D37). O PHP NÃO fala com o provedor de IA: ele chama o serviço Python local
 * (scripts/serve_ai.py), que tem o orquestrador, o roteador, o RAG, as respostas salvas e a chave do provedor.
 *
 *  - O navegador nunca vê o segredo do serviço nem a chave do provedor.
 *  - Texto do aluno só vai ao provedor depois do consentimento (sessão ou conta).
 *  - O histórico fica no banco do site, por aluno e por assunto, e pode ser apagado pela pessoa.
 *  - Em hospedagem pública (aluno_unico desligado) o chat exige login, para o histórico nunca ser de todo mundo.
 */

function ia_configurada(): bool
{
    return trim((string) config('ia_url')) !== '' && trim((string) config('ia_token')) !== '';
}

/** Dono do histórico: a conta logada; no uso local (um aluno só), 0; senão null (precisa entrar). */
function ia_usuario_id(): ?int
{
    $u = usuario_atual();
    if ($u !== null) {
        return (int) $u['id'];
    }
    return aluno_unico() ? 0 : null;
}

function ia_dados_usuario(int $id): array
{
    if ($id <= 0) {
        return ['ia_consentimento_em' => null, 'ia_chave' => null, 'ia_conectada_em' => null];
    }
    $st = db()->prepare('SELECT ia_consentimento_em, ia_chave, ia_conectada_em FROM usuarios WHERE id = :id');
    $st->execute([':id' => $id]);
    return $st->fetch() ?: ['ia_consentimento_em' => null, 'ia_chave' => null, 'ia_conectada_em' => null];
}

/* ------------------------------------------------------------ consentimento */

function ia_consentiu(): bool
{
    if (!empty($_SESSION['ia_ok'])) {
        return true;
    }
    $id = ia_usuario_id();
    return $id !== null && $id > 0 && !empty(ia_dados_usuario($id)['ia_consentimento_em']);
}

function ia_consentir(bool $sim): void
{
    $_SESSION['ia_ok'] = $sim;
    $id = ia_usuario_id();
    if ($id !== null && $id > 0) {
        db()->prepare('UPDATE usuarios SET ia_consentimento_em = :t WHERE id = :id')->execute([':t' => $sim ? time() : null, ':id' => $id]);
    }
}

/* ------------------------------------------------------- conta própria (cofre) */

function ia_conta_propria_ativa(): bool
{
    return config('ia_conta_propria') === true && strlen((string) config('ia_cofre_segredo')) >= 16 && function_exists('openssl_encrypt');
}

function ia_cofre_chave(): string
{
    return hash('sha256', 'tutor-ia-cofre|' . (string) config('ia_cofre_segredo'), true);
}

function ia_cifrar(string $texto): string
{
    $iv = random_bytes(12);
    $c = openssl_encrypt($texto, 'aes-256-gcm', ia_cofre_chave(), OPENSSL_RAW_DATA, $iv, $tag);
    if ($c === false) {
        throw new RuntimeException('Não consegui cifrar a chave.');
    }
    return base64_encode($iv . $tag . $c);
}

function ia_decifrar(string $b64): ?string
{
    $bin = base64_decode($b64, true);
    if ($bin === false || strlen($bin) < 29) {
        return null;
    }
    $t = openssl_decrypt(substr($bin, 28), 'aes-256-gcm', ia_cofre_chave(), OPENSSL_RAW_DATA, substr($bin, 0, 12), substr($bin, 12, 16));
    return $t === false ? null : $t;
}

/** Chave da conta própria do aluno logado (decifrada), ou null. */
function ia_chave_do_aluno(): ?string
{
    $id = ia_usuario_id();
    if ($id === null || $id <= 0 || !ia_conta_propria_ativa()) {
        return null;
    }
    $c = (string) (ia_dados_usuario($id)['ia_chave'] ?? '');
    return $c === '' ? null : ia_decifrar($c);
}

/* ----------------------------------------------------------------- HTTP */

/** POST JSON com verificação de certificado ligada. Retorna [status HTTP, corpo] ou lança exceção. */
function http_post_json(string $url, array $corpo, array $cabecalhos = [], int $timeout = 70): array
{
    $ch = curl_init($url);
    $opcoes = [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => json_encode($corpo, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_CONNECTTIMEOUT => 6,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_PROTOCOLS => CURLPROTO_HTTPS | CURLPROTO_HTTP,
        CURLOPT_HTTPHEADER => array_merge(['Content-Type: application/json', 'Accept: application/json'], $cabecalhos),
    ];
    $ca = ca_bundle();
    if ($ca !== null) {
        $opcoes[CURLOPT_CAINFO] = $ca;
    }
    curl_setopt_array($ch, $opcoes);
    $resposta = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $erro = curl_error($ch);
    curl_close($ch);
    if ($resposta === false) {
        throw new RuntimeException('Falha de rede: ' . $erro);
    }
    return [$status, (string) $resposta];
}

/** Chama o serviço de IA. Retorna ['status' => int, 'dados' => array|null]; status 0 = serviço fora do ar. */
function ia_chamar(string $caminho, array $corpo, ?string $chaveDoAluno = null): array
{
    $cab = ['X-AI-Token: ' . (string) config('ia_token')];
    if ($chaveDoAluno !== null && $chaveDoAluno !== '') {
        $cab[] = 'X-AI-User-Key: ' . $chaveDoAluno;
    }
    try {
        [$status, $texto] = http_post_json(rtrim((string) config('ia_url'), '/') . $caminho, $corpo, $cab);
    } catch (Throwable $e) {
        error_log('[tutor-enem] serviço de IA fora do ar: ' . $e->getMessage());
        return ['status' => 0, 'dados' => null];
    }
    $dados = json_decode($texto, true);
    return ['status' => $status, 'dados' => is_array($dados) ? $dados : null];
}

/* ------------------------------------------------------------ respostas JSON */

function ia_json(array $dados, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($dados, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

/** Como csrf_exigir(), mas responde JSON (os endpoints do chat são chamados por fetch). */
function ia_csrf_json(): void
{
    $enviado = (string) ($_POST['_csrf'] ?? '');
    $esperado = (string) ($_SESSION['csrf'] ?? '');
    if ($esperado === '' || $enviado === '' || !hash_equals($esperado, $enviado)) {
        ia_json(['ok' => false, 'erro' => 'Pedido inválido ou expirado. Recarregue a página.'], 403);
    }
}

/* ------------------------------------------------------------------ limite */

function ia_chave_limite(?int $uid): string
{
    return hash('sha256', 'ia|' . ($uid ? 'u' . $uid : 'ip' . (string) ($_SERVER['REMOTE_ADDR'] ?? 'desconhecido')));
}

function ia_dentro_do_limite(?int $uid): bool
{
    return contar_tentativas(db(), ia_chave_limite($uid), time() - (int) config('ia_janela_seg')) < (int) config('ia_limite_perguntas');
}

function ia_registrar_uso(?int $uid): void
{
    registrar_falha(db(), ia_chave_limite($uid));
}

/* ------------------------------------------------- limite diário por pessoa (D43)
 * Protege a chave do dono: cada pessoa tem N chamadas PAGAS ao modelo por dia (janela móvel de 24 h). Só contam as chamadas que o
 * serviço de fato cobrou (resposta gerada ou cronograma com IA); resposta salva, recusa antes do modelo, bloqueio, saudação e "só trechos"
 * não gastam nada e não contam. Não vale para quem conectou a própria conta, para o administrador nem para o uso local de uma pessoa só. */
const IA_DIA_SEG = 86400;

function ia_limite_diario(): int
{
    return max(0, (int) config('ia_limite_diario'));
}

/** O limite diário vale para esta pessoa? (não vale para o administrador, para o uso local nem para quem usa a própria chave) */
function ia_limite_diario_vale(?int $uid, bool $usaChaveDoAluno): bool
{
    return ia_limite_diario() > 0 && $uid !== null && $uid > 0 && !eh_admin() && !aluno_unico() && !$usaChaveDoAluno;
}

function ia_chave_dia(int $uid): string
{
    return hash('sha256', 'iadia|u' . $uid);
}

function ia_usos_no_dia(int $uid): int
{
    return contar_tentativas(db(), ia_chave_dia($uid), time() - IA_DIA_SEG);
}

/** Quantas chamadas pagas ainda restam a esta pessoa agora (null = sem limite). */
function ia_restantes_hoje(?int $uid, bool $usaChaveDoAluno): ?int
{
    if (!ia_limite_diario_vale($uid, $usaChaveDoAluno)) {
        return null;
    }
    return max(0, ia_limite_diario() - ia_usos_no_dia((int) $uid));
}

function ia_registrar_uso_diario(int $uid): void
{
    registrar_falha(db(), ia_chave_dia($uid));
}

function ia_msg_limite_diario(): string
{
    return 'Você chegou ao limite de ' . ia_limite_diario() . ' respostas com IA por dia (contado nas últimas 24 horas). '
         . 'O vídeo, o texto de apoio e as respostas já salvas continuam aqui; amanhã a IA libera de novo.';
}

/* --------------------------------------------------------------- histórico */

/** Mensagens do aluno neste assunto, da mais antiga para a mais nova. */
function ia_mensagens(int $usuarioId, int $assuntoId, int $limite = 20): array
{
    $st = db()->prepare('SELECT * FROM (SELECT * FROM chat_mensagens WHERE usuario_id = :u AND assunto_id = :a ORDER BY id DESC LIMIT :l) ORDER BY id ASC');
    $st->bindValue(':u', $usuarioId, PDO::PARAM_INT);
    $st->bindValue(':a', $assuntoId, PDO::PARAM_INT);
    $st->bindValue(':l', $limite, PDO::PARAM_INT);
    $st->execute();
    return $st->fetchAll();
}

function ia_gravar(int $usuarioId, int $assuntoId, string $area, string $pergunta, array $r): int
{
    $pdo = db();
    $pdo->prepare('INSERT INTO chat_mensagens (usuario_id, assunto_id, area, pergunta, resposta, fontes, origem, rotulo, modelo, resposta_id, criado_em)
                   VALUES (:u, :a, :ar, :p, :r, :f, :o, :ro, :m, :rid, :t)')
        ->execute([
            ':u' => $usuarioId, ':a' => $assuntoId, ':ar' => $area, ':p' => mb_substr($pergunta, 0, 700),
            ':r' => mb_substr((string) ($r['resposta'] ?? ''), 0, 6000),
            ':f' => json_encode($r['fontes'] ?? [], JSON_UNESCAPED_UNICODE), ':o' => (string) ($r['origem'] ?? 'trechos'),
            ':ro' => mb_substr((string) ($r['rotulo'] ?? ''), 0, 200), ':m' => isset($r['modelo']) ? mb_substr((string) $r['modelo'], 0, 80) : null,
            ':rid' => isset($r['id']) && is_int($r['id']) ? $r['id'] : null, ':t' => time(),
        ]);
    return (int) $pdo->lastInsertId();
}

function ia_apagar_historico(int $usuarioId): int
{
    $st = db()->prepare('DELETE FROM chat_mensagens WHERE usuario_id = :u');
    $st->execute([':u' => $usuarioId]);
    return $st->rowCount();
}

/** Uma linha em HTML: escapa tudo e só então transforma **negrito** em <strong>. */
function ia_linha_html(string $linha): string
{
    $s = htmlspecialchars($linha, ENT_QUOTES, 'UTF-8');
    return preg_replace('/\*\*(.+?)\*\*/u', '<strong>$1</strong>', $s) ?? $s;
}

/** Texto da resposta em parágrafos e listas ("- item"), já escapado: nenhum HTML do modelo passa. */
function ia_texto_html(string $texto): string
{
    $html = '';
    $par = [];
    $lista = [];
    $fechar = function () use (&$html, &$par, &$lista): void {
        if ($par !== []) {
            $html .= '<p>' . implode('<br>', array_map('ia_linha_html', $par)) . '</p>';
            $par = [];
        }
        if ($lista !== []) {
            $html .= '<ul>' . implode('', array_map(fn ($i) => '<li>' . ia_linha_html($i) . '</li>', $lista)) . '</ul>';
            $lista = [];
        }
    };
    foreach (explode("\n", trim(str_replace("\r\n", "\n", $texto))) as $linha) {
        $linha = rtrim($linha);
        if (trim($linha) === '') {
            $fechar();
        } elseif (preg_match('/^\s*[-•]\s+(.*)$/u', $linha, $m) === 1) {
            if ($par !== []) {
                $fechar();
            }
            $lista[] = $m[1];
        } else {
            if ($lista !== []) {
                $fechar();
            }
            $par[] = trim($linha);
        }
    }
    $fechar();
    return $html;
}

/** Endereço do retorno do OpenRouter: ao lado do retorno do Google, se ele estiver configurado; senão, só em teste local. */
function ia_retorno_url(): string
{
    $google = trim((string) config('google_redirect_uri'));
    if ($google !== '') {
        return (string) preg_replace('#[^/]*$#', 'ia-retorno.php', $google);
    }
    $host = (string) ($_SERVER['HTTP_HOST'] ?? '127.0.0.1:8090');
    if (preg_match('/^(127\.0\.0\.1|localhost)(:\d{2,5})?$/', $host) !== 1) {
        $host = '127.0.0.1:8090';
    }
    return 'http://' . $host . u('ia-retorno.php');
}
