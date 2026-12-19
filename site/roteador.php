<?php
declare(strict_types=1);

/**
 * Roteador do servidor embutido do PHP (somente desenvolvimento): `php -S 127.0.0.1:8080 -t public roteador.php`.
 * Sem ele, o servidor embutido devolve a página inicial para qualquer endereço sem extensão e mostra o 404 em inglês.
 * Arquivos e páginas que existem seguem normalmente; o resto recebe um 404 em português, no layout do site.
 * Em Apache ou Nginx, o equivalente é configurar o ErrorDocument 404 ou o try_files.
 */

$caminho = rawurldecode((string) parse_url((string) ($_SERVER['REQUEST_URI'] ?? '/'), PHP_URL_PATH));
$raiz = __DIR__ . '/public';
$alvo = realpath($raiz . $caminho);

if ($alvo !== false && str_starts_with($alvo, realpath($raiz) . DIRECTORY_SEPARATOR)) {
    if (is_file($alvo)) {
        return false;                       // arquivo ou página PHP que existe: o servidor cuida
    }
    if (is_dir($alvo) && is_file($alvo . '/index.php')) {
        return false;                       // pasta com index.php (ex.: /admin/)
    }
}
if ($caminho === '/' || $caminho === '') {
    return false;
}

require $raiz . '/../app/layout.php';
http_response_code(404);
abrir_app('Página não encontrada', '');
echo '<h1>Página não encontrada</h1><p>O endereço <code>' . h($caminho) . '</code> não existe neste site.</p>'
   . '<p><a class="btn" href="' . h(u('index.php')) . '">Ir para a página inicial</a> '
   . '<a class="btn btn--secundario" href="' . h(u('biblioteca.php')) . '">Ver as aulas</a></p>';
fechar_app();
