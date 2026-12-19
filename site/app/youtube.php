<?php
declare(strict_types=1);

/**
 * Funções para incorporar vídeos do YouTube com segurança.
 * - Extrai e valida o ID (11 caracteres) a partir de uma URL ou do próprio ID.
 * - Só aceita hosts do YouTube.
 * - Monta a URL do player (youtube-nocookie) e o HTML com link para assistir no YouTube.
 * Nada é baixado: o navegador do aluno carrega o player oficial.
 */

const YT_ID_REGEX = '/^[A-Za-z0-9_-]{11}$/';

function h(string $texto): string
{
    return htmlspecialchars($texto, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/** Retorna o ID do vídeo (11 caracteres) ou null se a entrada não for válida. */
function youtube_id_from_url(string $entrada): ?string
{
    $entrada = trim($entrada);

    if (preg_match(YT_ID_REGEX, $entrada) === 1) {
        return $entrada;
    }

    $partes = parse_url($entrada);
    if ($partes === false || empty($partes['host'])) {
        return null;
    }

    $esquema = strtolower($partes['scheme'] ?? '');
    if (!in_array($esquema, ['http', 'https'], true)) {
        return null;
    }

    $host = strtolower($partes['host']);
    $host = preg_replace('/^(www\.|m\.)/', '', $host) ?? $host;
    $caminho = $partes['path'] ?? '';
    $id = null;

    if ($host === 'youtu.be') {
        $id = explode('/', ltrim($caminho, '/'))[0];
    } elseif (in_array($host, ['youtube.com', 'youtube-nocookie.com'], true)) {
        if ($caminho === '/watch') {
            parse_str($partes['query'] ?? '', $consulta);
            $v = $consulta['v'] ?? null;
            $id = is_string($v) ? $v : null;
        } elseif (preg_match('#^/(embed|shorts|live|v)/([^/?\#]+)#', $caminho, $m) === 1) {
            $id = $m[2];
        }
    }

    return ($id !== null && preg_match(YT_ID_REGEX, $id) === 1) ? $id : null;
}

/** Lê o ponto de início em segundos (t=90, t=90s, t=1m30s ou start=90). */
function youtube_inicio_segundos(string $url): int
{
    $partes = parse_url(trim($url));
    if ($partes === false) {
        return 0;
    }
    parse_str($partes['query'] ?? '', $q);
    $bruto = $q['t'] ?? $q['start'] ?? '';
    if (!is_string($bruto) || $bruto === '') {
        return 0;
    }
    if (ctype_digit($bruto)) {
        return min((int) $bruto, 86400);
    }
    if (preg_match('/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/', $bruto, $m) === 1) {
        $segundos = ((int) ($m[1] ?? 0)) * 3600 + ((int) ($m[2] ?? 0)) * 60 + (int) ($m[3] ?? 0);
        return min($segundos, 86400);
    }
    return 0;
}

/** URL do player incorporado (domínio de privacidade aprimorada). */
function youtube_embed_url(string $id, int $inicio = 0, bool $autoplay = false): string
{
    $parametros = [
        'rel' => 0,
        'playsinline' => 1,
        'hl' => 'pt-BR',
        'cc_lang_pref' => 'pt',
    ];
    if ($inicio > 0) {
        $parametros['start'] = $inicio;
    }
    if ($autoplay) {
        $parametros['autoplay'] = 1;
    }
    return 'https://www.youtube-nocookie.com/embed/' . rawurlencode($id) . '?' . http_build_query($parametros);
}

/** Link para assistir no YouTube. */
function youtube_watch_url(string $id, int $inicio = 0): string
{
    $url = 'https://www.youtube.com/watch?v=' . rawurlencode($id);
    return $inicio > 0 ? $url . '&t=' . $inicio . 's' : $url;
}

/** HTML com o player (iframe) e o link "Assistir no YouTube". $id deve ter sido validado. */
function youtube_player_html(string $id, string $titulo, int $inicio = 0): string
{
    if (preg_match(YT_ID_REGEX, $id) !== 1) {
        return '<p class="aviso aviso--erro" role="alert">Vídeo indisponível.</p>';
    }
    $src = h(youtube_embed_url($id, $inicio));
    $watch = h(youtube_watch_url($id, $inicio));
    $t = h($titulo);

    return <<<HTML
<div class="video">
  <iframe src="{$src}" title="{$t}" loading="lazy"
    allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
    referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
</div>
<p class="video__link"><a href="{$watch}" target="_blank" rel="noopener noreferrer">Assistir no YouTube<span class="so-leitor"> (abre em nova aba)</span></a></p>
HTML;
}

/** HTML do modo leve: botão que carrega o player só ao clicar (usa o JavaScript do guia). */
function youtube_cartao_leve_html(string $id, string $titulo, int $inicio = 0): string
{
    if (preg_match(YT_ID_REGEX, $id) !== 1) {
        return '<p class="aviso aviso--erro" role="alert">Vídeo indisponível.</p>';
    }
    $embed = h(youtube_embed_url($id, $inicio));
    $watch = h(youtube_watch_url($id, $inicio));
    $t = h($titulo);

    return <<<HTML
<div class="video video--leve" data-embed="{$embed}" data-titulo="{$t}">
  <button type="button" class="video__tocar" data-yt-play>
    <span class="so-leitor">Reproduzir: {$t}</span>
    <span class="video__icone" aria-hidden="true"></span>
  </button>
</div>
<p class="video__link"><a href="{$watch}" target="_blank" rel="noopener noreferrer">Assistir no YouTube<span class="so-leitor"> (abre em nova aba)</span></a></p>
HTML;
}
