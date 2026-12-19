<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/calendario.php';

/**
 * Baixa o plano de estudo como arquivo .ics (um evento de dia inteiro por dia com plano).
 *   calendario-ics.php              a partir de hoje, até onde houver plano
 *   calendario-ics.php?dia=AAAA-MM-DD   só aquele dia
 * Somente leitura: não grava nada.
 */
$hoje = date('Y-m-d');
$dia = data_valida(isset($_GET['dia']) && is_string($_GET['dia']) ? $_GET['dia'] : null);
if (isset($_GET['dia']) && $dia === null) {
    http_response_code(400);
    exit('Data inválida.');
}
$de = $dia ?? $hoje;
$ate = $dia ?? date('Y-m-d', strtotime('+365 days'));

$porDia = eventos_do_periodo($de, $ate);
if (!plano_exportavel($de, $ate)) {
    http_response_code(404);
    abrir_app('Nada para exportar', 'calendario');
    echo '<h1>Nenhum plano de estudo para exportar</h1><p>Não há plano gravado' . ($dia ? ' para ' . h(data_extenso($dia)) : ' a partir de hoje')
       . '. Grave o plano na aba Plano do app de questões e tente de novo.</p>'
       . '<p><a class="btn" href="' . h(u('calendario.php')) . '">Voltar ao calendário</a></p>';
    fechar_app();
    exit;
}

header('Content-Type: text/calendar; charset=utf-8');
header('Content-Disposition: attachment; filename="tutor-enem-' . ($dia ?? 'plano') . '.ics"');
header('Cache-Control: no-store');
echo ics_gerar($porDia);
