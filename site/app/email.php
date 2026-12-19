<?php
declare(strict_types=1);

require_once __DIR__ . '/config.php';

/**
 * Envio de e-mail dos lembretes. Duas saídas:
 *  - SMTP, quando `smtp_host` está configurado (STARTTLS, TLS direto ou, só em teste, sem criptografia);
 *  - arquivo .eml em database/outbox/, quando não está: nada sai do computador e dá para ler a mensagem.
 * Os campos que vêm de fora (destinatário, assunto, nome) são limpos de quebras de linha, para ninguém injetar cabeçalhos.
 */

function email_limpar_cabecalho(string $v): string
{
    return trim(preg_replace('/[\x00-\x1f\x7f]+/', ' ', $v) ?? '');
}

function email_assunto(string $assunto): string
{
    return '=?UTF-8?B?' . base64_encode(email_limpar_cabecalho($assunto)) . '?=';
}

/** Monta a mensagem completa (cabeçalhos e corpo em texto, UTF-8, quoted-printable). */
function email_montar(string $para, string $assunto, string $texto, string $de, string $nomeDe = 'Tutor Enem'): string
{
    $para = email_limpar_cabecalho($para);
    $de = email_limpar_cabecalho($de);
    $cab = [
        'Date: ' . date('r'),
        'From: =?UTF-8?B?' . base64_encode(email_limpar_cabecalho($nomeDe)) . '?= <' . $de . '>',
        'To: <' . $para . '>',
        'Subject: ' . email_assunto($assunto),
        'Message-ID: <' . bin2hex(random_bytes(12)) . '@tutor-enem.local>',
        'MIME-Version: 1.0',
        'Content-Type: text/plain; charset=UTF-8',
        'Content-Transfer-Encoding: quoted-printable',
    ];
    $corpo = quoted_printable_encode(str_replace(["\r\n", "\r"], "\n", $texto));
    return implode("\r\n", $cab) . "\r\n\r\n" . str_replace("\n", "\r\n", str_replace("\r\n", "\n", $corpo)) . "\r\n";
}

/** Conversa SMTP simples. Lança exceção em qualquer resposta inesperada. */
function email_smtp(string $para, string $de, string $mensagem): void
{
    $host = (string) config('smtp_host');
    $porta = (int) config('smtp_port');
    $seg = (string) config('smtp_seguranca');
    $ctx = stream_context_create(['ssl' => ['verify_peer' => true, 'verify_peer_name' => true, 'cafile' => ca_bundle_email()]]);
    $alvo = ($seg === 'tls' ? 'tls://' : 'tcp://') . $host . ':' . $porta;
    $s = @stream_socket_client($alvo, $errno, $errstr, 12, STREAM_CLIENT_CONNECT, $ctx);
    if (!$s) {
        throw new RuntimeException("SMTP: não conectou em $host:$porta ($errstr)");
    }
    stream_set_timeout($s, 15);
    $ler = function () use ($s): array {
        $linhas = [];
        do {
            $l = fgets($s, 1024);
            if ($l === false) {
                throw new RuntimeException('SMTP: conexão encerrada');
            }
            $linhas[] = rtrim($l);
        } while (isset($l[3]) && $l[3] === '-');
        return [(int) substr($linhas[0], 0, 3), implode("\n", $linhas)];
    };
    $cmd = function (string $c, array $esperados) use ($s, $ler): string {
        fwrite($s, $c . "\r\n");
        [$cod, $txt] = $ler();
        if (!in_array($cod, $esperados, true)) {
            throw new RuntimeException('SMTP: resposta inesperada (' . $cod . ')');
        }
        return $txt;
    };
    try {
        [$cod] = $ler();
        if ($cod !== 220) {
            throw new RuntimeException('SMTP: servidor não aceitou a conexão');
        }
        $cmd('EHLO tutor-enem.local', [250]);
        if ($seg === 'starttls') {
            $cmd('STARTTLS', [220]);
            if (!stream_socket_enable_crypto($s, true, STREAM_CRYPTO_METHOD_TLS_CLIENT)) {
                throw new RuntimeException('SMTP: não consegui ligar a criptografia');
            }
            $cmd('EHLO tutor-enem.local', [250]);
        }
        $usuario = (string) config('smtp_usuario');
        if ($usuario !== '') {
            if ($seg === 'nenhuma' && !in_array($host, ['127.0.0.1', 'localhost'], true)) {
                throw new RuntimeException('SMTP: não envio senha sem criptografia para fora do computador');
            }
            $cmd('AUTH LOGIN', [334]);
            $cmd(base64_encode($usuario), [334]);
            $cmd(base64_encode((string) config('smtp_senha')), [235]);
        }
        $cmd('MAIL FROM:<' . $de . '>', [250]);
        $cmd('RCPT TO:<' . $para . '>', [250, 251]);
        $cmd('DATA', [354]);
        // "dot-stuffing": linha que começa com ponto ganha outro ponto
        $corpo = preg_replace('/^\./m', '..', $mensagem) ?? $mensagem;
        fwrite($s, $corpo . ".\r\n");
        [$cod] = $ler();
        if ($cod !== 250) {
            throw new RuntimeException('SMTP: a mensagem foi recusada (' . $cod . ')');
        }
        $cmd('QUIT', [221]);
    } finally {
        fclose($s);
    }
}

function ca_bundle_email(): ?string
{
    require_once __DIR__ . '/google.php';
    return ca_bundle();
}

/**
 * Envia (ou guarda em arquivo). Retorna uma frase com o que aconteceu.
 */
function email_enviar(string $para, string $assunto, string $texto): string
{
    if (filter_var($para, FILTER_VALIDATE_EMAIL) === false) {
        throw new InvalidArgumentException('destinatário inválido');
    }
    $de = trim((string) config('smtp_remetente'));
    if ($de === '' || filter_var($de, FILTER_VALIDATE_EMAIL) === false) {
        $de = 'lembretes@tutor-enem.local';
    }
    $msg = email_montar($para, $assunto, $texto, $de);
    if (trim((string) config('smtp_host')) !== '') {
        email_smtp($para, $de, $msg);
        return 'enviado por SMTP';
    }
    $pasta = dirname(__DIR__) . '/database/outbox';
    if (!is_dir($pasta) && !mkdir($pasta, 0775, true) && !is_dir($pasta)) {
        throw new RuntimeException('não consegui criar ' . $pasta);
    }
    $arq = $pasta . '/' . date('Ymd-His') . '-' . bin2hex(random_bytes(3)) . '.eml';
    file_put_contents($arq, $msg);
    return 'guardado em ' . $arq . ' (sem servidor de e-mail configurado)';
}
