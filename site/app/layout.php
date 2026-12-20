<?php
declare(strict_types=1);

require_once __DIR__ . '/config.php';
require_once __DIR__ . '/youtube.php';
require_once __DIR__ . '/dados.php';
require_once __DIR__ . '/db.php';
require_once __DIR__ . '/auth.php';
require_once __DIR__ . '/aulas_repo.php';
require_once __DIR__ . '/progresso.php';
require_once __DIR__ . '/integracao.php';
require_once __DIR__ . '/google.php';
require_once __DIR__ . '/contas.php';
require_once __DIR__ . '/cadastro.php';
require_once __DIR__ . '/ia.php';
require_once __DIR__ . '/cronograma.php';
require_once __DIR__ . '/pratica.php';

// Erros nunca aparecem para o visitante; ficam no registro do servidor.
ini_set('display_errors', '0');
set_exception_handler(function (Throwable $e): void {
    error_log('[tutor-enem] ' . $e::class . ': ' . $e->getMessage() . ' em ' . $e->getFile() . ':' . $e->getLine());
    if (!headers_sent()) {
        http_response_code(500);
    }
    echo '<!doctype html><meta charset="utf-8"><title>Erro</title>'
       . '<p>Ocorreu um erro. Tente novamente em instantes.</p>';
});

// Cabeçalhos de segurança (ver layout-web/referencias/video-youtube.md)
header("Content-Security-Policy: default-src 'self'; img-src 'self' data:; "
     . "frame-src https://www.youtube-nocookie.com; style-src 'self'; script-src 'self'; "
     . "base-uri 'self'; form-action 'self'; frame-ancestors 'self'; object-src 'none'");
header('Referrer-Policy: strict-origin-when-cross-origin');
header('X-Content-Type-Options: nosniff');
header('Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()');   // o site não usa nenhum desses recursos
if (config('forcar_https') || (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')) {
    header('Strict-Transport-Security: max-age=31536000');   // o navegador passa a usar só HTTPS neste domínio por 1 ano
}
header_remove('X-Powered-By');   // não anuncia a versão do PHP

// Retoma a sessão só de quem já tem o cookie (visitante anônimo não ganha sessão).
iniciar_sessao(false);

/** Endereço de um arquivo de assets com ?v=data de modificação: ao mudar o arquivo, o navegador e a CDN buscam o novo em vez de usar a cópia guardada por 7 dias. */
function asset(string $arquivo): string
{
    $raiz = dirname(__DIR__);
    foreach (['public_html', 'public'] as $pasta) {
        $f = $raiz . '/' . $pasta . '/' . $arquivo;
        if (is_file($f)) {
            return u($arquivo) . '?v=' . filemtime($f);
        }
    }
    return u($arquivo);
}

function cabeca(string $titulo, bool $indexavel = false): void
{
    if (!$indexavel) {
        header('X-Robots-Tag: noindex, nofollow');   // painel, aulas do aluno, login e admin não são para buscadores
    }
    $t = h($titulo);
    $robots = $indexavel ? '' : "
  <meta name=\"robots\" content=\"noindex, nofollow\">";
    $cssTokens = h(asset('assets/css/tokens.css'));
    $cssComp = h(asset('assets/css/componentes.css'));
    $cssApp = h(asset('assets/css/app.css'));
    $js = h(asset('assets/js/app.js'));
    $jsTema = h(asset('assets/js/tema.js'));
    echo <<<HTML
<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{$t} · Tutor Enem</title>
  <meta name="description" content="Videoaulas do Enem organizadas por área e assunto, com acompanhamento do seu progresso.">{$robots}
  <meta property="og:type" content="website">
  <meta property="og:locale" content="pt_BR">
  <meta property="og:site_name" content="Tutor Enem">
  <meta property="og:title" content="{$t} · Tutor Enem">
  <meta property="og:description" content="Videoaulas do Enem organizadas por área e assunto, com acompanhamento do seu progresso.">
  <link rel="icon" href="data:,">
  <link rel="stylesheet" href="{$cssTokens}">
  <link rel="stylesheet" href="{$cssComp}">
  <link rel="stylesheet" href="{$cssApp}">
  <script src="{$jsTema}"></script>
  <script src="{$js}" defer></script>
</head>
<body>
<a class="pular" href="#principal">Pular para o conteúdo</a>

HTML;
}

/** Botão que alterna entre o tema claro e o escuro (o texto e o estado são ajustados por assets/js/tema.js). */
function botao_tema(): string
{
    return '<button type="button" class="tema-btn" data-tema-alternar aria-label="Mudar para o modo escuro">'
        . '<svg class="tema-btn__lua" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
        . '<svg class="tema-btn__sol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
        . '<span class="tema-btn__texto">Modo escuro</span></button>';
}

function logo(): string
{
    return '<a class="logo" href="' . h(u('index.php')) . '" aria-label="Tutor Enem, página inicial">Tutor <span class="marca-texto">Enem</span></a>';
}

/** Estrutura pública (divulgação). */
function abrir_publico(string $titulo): void
{
    cabeca($titulo, true);
    $entrar = h(u('painel.php'));
    $tema = botao_tema();
    $logado = usuario_atual();
    $rotuloPainel = $logado !== null ? 'Meu painel' : 'Painel';
    if ($logado !== null) {    // quem já entrou vê o próprio nome (atalho para a conta) e o Sair, em vez de "Entrar"
        $google = '<span class="usuario" id="logado"><a class="usuario__nome" href="' . h(u('conta.php')) . '" title="Minha conta">' . h((string) $logado['nome']) . '</a>'
                . '<form method="post" action="' . h(u('sair.php')) . '">' . csrf_campo() . '<button type="submit" class="btn btn--sutil">Sair</button></form></span>';
    } else {
        $google = contas_ativas() ? '<a class="btn btn--secundario" href="' . h(u('entrar.php')) . '">Entrar</a>' : '';
    }
    echo '<header class="topo-publico"><div class="container topo-publico__in">' . logo() . <<<HTML

  <nav aria-label="Principal" class="topo-publico__nav">
    <a href="#areas">Áreas</a>
    <a href="#como-funciona">Como funciona</a>
    <a href="#amostra">Aula de amostra</a>
    <a href="#duvidas">Dúvidas</a>
    <a href="{$entrar}" class="nav-painel">{$rotuloPainel}</a>
  </nav>
  <div class="topo-publico__dir">{$tema}{$google}</div>
</div></header>
<main id="principal">

HTML;
}

function fechar_publico(): void
{
    $logo = logo();
    $priv = h(u('privacidade.php'));
    echo <<<HTML

</main>
<footer class="rodape">
  <div class="container rodape__in">
    <p>{$logo}</p>
    <p><a href="{$priv}">Privacidade</a></p>
    <p class="rodape__nota">Os vídeos são de canais do YouTube e tocam pelo player oficial. Foram conferidos pelo autor do projeto, não por um professor.</p>
    <p><a href="#principal">Voltar ao topo</a></p>
  </div>
</footer>
</body>
</html>
HTML;
}

/** Estrutura do sistema (painel, aula, biblioteca, administração). */
function abrir_app(string $titulo, string $ativo): void
{
    cabeca($titulo);
    $continuar = aula_para_continuar();
    $itens = [
        'inicio'     => [u('index.php'), 'Página inicial'],
        'painel'     => [u('painel.php'), 'Painel'],
        'calendario' => [u('calendario.php'), 'Calendário'],
        'biblioteca' => [u('biblioteca.php'), 'Biblioteca de aulas'],
    ];
    if (questoes_modo() !== null) {          // o app local (se ligado) ou as questões do próprio site (carregadas por database/carregar-questoes.php)
        $itens['questoes'] = [u('questoes.php'), 'Questões'];
    }
    if ($continuar !== null) {
        $itens['aula'] = [u('aula.php?id=' . (int) $continuar['id']), 'Continuar estudando'];
    }
    if (cron_disponivel()) {
        $itens['cronograma'] = [u('cronograma.php'), 'Cronograma'];
    }
    $usuario = usuario_atual();
    if ($usuario !== null && $usuario['papel'] === 'admin') {
        $itens['admin_aulas'] = [u('admin/aulas.php'), 'Gerenciar aulas'];
        $itens['admin_assuntos'] = [u('admin/assuntos.php'), 'Gerenciar assuntos'];
        $itens['admin_contas'] = [u('admin/contas.php'), 'Gerenciar contas'];
    }
    $nav = '';
    foreach ($itens as $chave => [$href, $rotulo]) {
        $atual = $chave === $ativo ? ' aria-current="page"' : '';
        $nav .= '<li><a href="' . h($href) . '"' . $atual . '>' . h($rotulo) . '</a></li>';
    }

    if ($usuario !== null) {
        $quem = '<div class="usuario"><a href="' . h(u('conta.php')) . '">' . h($usuario['nome']) . '</a>'
              . '<form method="post" action="' . h(u('sair.php')) . '">' . csrf_campo()
              . '<button type="submit" class="btn btn--sutil">Sair</button></form></div>';
    } elseif (contas_ativas()) {
        $quem = '<div class="usuario"><a class="btn btn--sutil" href="' . h(u('entrar.php')) . '">Entrar</a>'
              . '<a class="btn btn--sutil" href="' . h(u('cadastrar.php')) . '">Criar conta</a></div>';
    } else {
        $quem = aluno_unico() ? '<p class="usuario meta">Estudo neste computador</p>' : '';
    }
    $home = h(u('index.php'));
    $logo = logo();
    $tema = botao_tema();

    echo <<<HTML
<div class="app">
  <header class="app__topo">
    <div class="app__topo-in">
{$logo}
      <details class="menu-movel">
        <summary><svg class="menu-movel__icone" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true" focusable="false"><line class="l1" x1="4" y1="7" x2="20" y2="7"/><line class="l2" x1="4" y1="12" x2="20" y2="12"/><line class="l3" x1="4" y1="17" x2="20" y2="17"/></svg><span class="so-leitor">Menu</span></summary>
        <nav aria-label="Principal (celular)"><ul>{$nav}</ul></nav>
      </details>
      <div class="app__topo-dir">{$tema}{$quem}</div>
    </div>
  </header>
  <nav class="app__lateral" aria-label="Principal"><ul>{$nav}</ul></nav>
  <main class="app__principal" id="principal">

HTML;
}

function fechar_app(): void
{
    $home = h(u('index.php'));
    $priv = h(u('privacidade.php'));
    echo <<<HTML

  </main>
  <footer class="app__rodape"><p>Tutor Enem · <a href="{$home}">Página inicial</a> · <a href="{$priv}">Privacidade</a></p></footer>
</div>
</body>
</html>
HTML;
}

/** Página simples e centralizada (login). */
function abrir_simples(string $titulo, bool $indexavel = false): void
{
    cabeca($titulo, $indexavel);
    echo '<div class="simples__tema">' . botao_tema() . '</div><main id="principal" class="simples"><div class="simples__in">' . logo();
}

function fechar_simples(): void
{
    echo '</div></main></body></html>';
}

/** Pequena ajuda para mensagens de erro de campo (id usado no aria-describedby). */
function erro_campo(array $erros, string $nome): string
{
    return isset($erros[$nome])
        ? '<p class="campo__erro" id="erro-' . h($nome) . '">' . h($erros[$nome]) . '</p>'
        : '';
}
