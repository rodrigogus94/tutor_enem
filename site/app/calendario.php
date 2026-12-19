<?php
declare(strict_types=1);

require_once __DIR__ . '/progresso.php';
require_once __DIR__ . '/integracao.php';
require_once __DIR__ . '/cronograma.php';

/**
 * Calendário de estudo: junta, por dia, o plano gravado no app de questões, as aulas concluídas e os provões.
 * Também monta o que vai para a agenda do aluno (arquivo .ics e link "Adicionar ao Google Agenda").
 * Nada aqui grava dados nem fala com a internet: o link do Google só é aberto quando a pessoa clica.
 */

const MESES_PT = ['', 'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const DIAS_SEMANA_PT = ['domingo', 'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado'];
const DIAS_SEMANA_CURTO = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];

/** Valida "YYYY-MM-DD" (data real). Retorna a própria data ou null. */
function data_valida(?string $s): ?string
{
    if ($s === null || preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $s, $m) !== 1) {
        return null;
    }
    return checkdate((int) $m[2], (int) $m[3], (int) $m[1]) && (int) $m[1] >= 2000 && (int) $m[1] <= 2100 ? $s : null;
}

/** Valida "YYYY-MM". Retorna o primeiro dia do mês (YYYY-MM-01) ou null. */
function mes_valido(?string $s): ?string
{
    if ($s === null || preg_match('/^(\d{4})-(\d{2})$/', $s) !== 1) {
        return null;
    }
    return data_valida($s . '-01');
}

/** "sábado, 19 de dezembro de 2026" */
function data_extenso(string $iso): string
{
    $t = strtotime($iso . ' 12:00:00');
    return DIAS_SEMANA_PT[(int) date('w', $t)] . ', ' . (int) date('j', $t) . ' de ' . MESES_PT[(int) date('n', $t)] . ' de ' . date('Y', $t);
}

/** Eventos do período, por data: tipos plano, revisao, aula e provao. */
/** Há alguma atividade de plano de estudo no período (isto é, algo que valha exportar para a agenda)? */
function plano_exportavel(string $de, string $ate): bool
{
    foreach (eventos_do_periodo($de, $ate) as $dia => $evs) {
        if (resumo_para_agenda((string) $dia, $evs) !== null) {
            return true;
        }
    }
    return false;
}

function eventos_do_periodo(string $de, string $ate): array
{
    $ev = [];
    foreach (plano_entre($de, $ate) as $dia => $p) {
        if ($p['revisao'] > 0) {
            $ev[$dia][] = ['tipo' => 'revisao', 'rotulo' => 'Revisão do caderno de erros',
                           'detalhe' => questoes_rotulo($p['revisao']), 'minutos' => null, 'feito' => false, 'link' => null];
        }
        // Uma entrada por habilidade (explicação e reforço juntos), para o dia não virar uma lista enorme.
        $porHab = [];
        foreach ($p['itens'] as $it) {
            $k = $it['codigo'] !== '' ? $it['codigo'] : $it['descricao'];
            $porHab[$k]['codigo'] = $it['codigo'];
            $porHab[$k]['descricao'] = $it['descricao'];
            $porHab[$k]['partes'][] = tipo_plano_rotulo($it['tipo']) . ' (' . questoes_rotulo($it['quantidade']) . ')';
            $porHab[$k]['questoes'] = ($porHab[$k]['questoes'] ?? 0) + $it['quantidade'];
            $porHab[$k]['minutos'] = ($porHab[$k]['minutos'] ?? 0) + $it['minutos'];
            $porHab[$k]['feito'] = ($porHab[$k]['feito'] ?? true) && $it['feito'];
        }
        foreach ($porHab as $nome => $h) {
            $ev[$dia][] = ['tipo' => 'plano', 'rotulo' => ($h['codigo'] !== '' ? $h['codigo'] : (string) $nome) . ' · ' . $h['questoes'] . ' q',
                           'detalhe' => implode(' + ', $h['partes']), 'minutos' => $h['minutos'] > 0 ? $h['minutos'] : null,
                           'feito' => $h['feito'], 'link' => null, 'descricao' => $h['descricao']];
        }
    }
    foreach (aulas_concluidas_entre($de, $ate) as $dia => $aulas) {
        foreach ($aulas as $a) {
            $ev[$dia][] = ['tipo' => 'aula', 'rotulo' => 'Aula concluída: ' . $a['titulo'], 'detalhe' => $a['assunto'],
                           'minutos' => null, 'feito' => true, 'link' => u('aula.php?id=' . $a['id'])];
        }
    }
    foreach (provoes_entre($de, $ate) as $pv) {
        $ev[$pv['data']][] = ['tipo' => 'provao', 'rotulo' => modo_provao_rotulo($pv['modo']),
                              'detalhe' => $pv['acertos'] . ' de ' . $pv['questoes'] . ' acertos' . ($pv['em_branco'] > 0 ? ' (' . $pv['em_branco'] . ' em branco)' : ''),
                              'minutos' => null, 'feito' => true, 'link' => null];
    }
    foreach (cron_eventos($de, $ate) as $dia => $lista) {          // cronograma até o Enem (D40)
        foreach ($lista as $e) {
            $ev[$dia][] = $e;
        }
    }
    ksort($ev);
    return $ev;
}

/** Rótulo curto do tipo de evento (o tipo nunca é indicado só pela cor). */
function tipo_evento_rotulo(string $tipo): string
{
    return ['plano' => 'Plano', 'revisao' => 'Revisão', 'aula' => 'Aula', 'provao' => 'Provão', 'cron' => 'Cronograma'][$tipo] ?? $tipo;
}

/**
 * O que vai para a agenda em um dia: título e descrição do plano de estudo daquele dia, ou null se não há plano.
 * Só o plano (o futuro) vai para a agenda; aulas concluídas e provões já aconteceram.
 */
function resumo_para_agenda(string $dia, array $eventos): ?array
{
    $linhas = [];
    $min = 0;
    foreach ($eventos as $e) {
        if (!in_array($e['tipo'], ['plano', 'revisao', 'cron'], true)) {
            continue;
        }
        $linhas[] = '- ' . $e['rotulo'] . ': ' . $e['detalhe'] . ($e['minutos'] ? ' (' . $e['minutos'] . ' min)' : '');
        $min += (int) $e['minutos'];
    }
    if ($linhas === []) {
        return null;
    }
    $desc = implode("\n", $linhas) . ($min > 0 ? "\nTempo estimado: " . $min . ' min' : '');
    $app = (string) config('app_url');
    if ($app !== '') {
        $desc .= "\nPratique no app: " . $app;
    }
    return ['titulo' => 'Tutor Enem: estudo do dia', 'descricao' => $desc, 'dia' => $dia];
}

/** Link "Adicionar ao Google Agenda" (evento de dia inteiro). Só abre o Google quando a pessoa clica. */
function google_agenda_url(array $resumo): string
{
    $fim = date('Ymd', strtotime($resumo['dia'] . ' +1 day'));
    $q = http_build_query([
        'action' => 'TEMPLATE',
        'text' => $resumo['titulo'],
        'dates' => date('Ymd', strtotime($resumo['dia'])) . '/' . $fim,
        'details' => mb_substr($resumo['descricao'], 0, 1500),
    ], '', '&', PHP_QUERY_RFC3986);
    return 'https://calendar.google.com/calendar/render?' . $q;
}

/* ----------------------------------------------------------------- iCalendar */

/** Escapa texto de um campo iCalendar (RFC 5545): barra, ponto e vírgula, vírgula e quebras de linha. */
function ics_escapar(string $t): string
{
    $t = str_replace(["\r\n", "\r"], "\n", $t);
    return str_replace(['\\', ';', ',', "\n"], ['\\\\', '\\;', '\\,', '\\n'], $t);
}

/** Dobra a linha em 75 bytes (RFC 5545), sem cortar caracteres UTF-8 no meio. */
function ics_dobrar(string $linha): string
{
    if (strlen($linha) <= 75) {
        return $linha;
    }
    $partes = [];
    $atual = '';
    foreach (mb_str_split($linha, 1, 'UTF-8') as $c) {
        $limite = $partes === [] ? 75 : 74;   // a continuação começa com um espaço
        if (strlen($atual) + strlen($c) > $limite) {
            $partes[] = $atual;
            $atual = '';
        }
        $atual .= $c;
    }
    $partes[] = $atual;
    return implode("\r\n ", $partes);
}

/**
 * Arquivo .ics com um evento de dia inteiro por dia que tem plano de estudo.
 * @param array<string, array> $porDia  data => eventos (de eventos_do_periodo)
 */
function ics_gerar(array $porDia): string
{
    $agora = gmdate('Ymd\THis\Z');
    $l = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Tutor Enem//Calendario de estudo//PT-BR', 'CALSCALE:GREGORIAN',
          'METHOD:PUBLISH', 'X-WR-CALNAME:Tutor Enem', 'X-WR-TIMEZONE:' . date_default_timezone_get()];
    foreach ($porDia as $dia => $eventos) {
        $r = resumo_para_agenda((string) $dia, $eventos);
        if ($r === null) {
            continue;
        }
        $ini = date('Ymd', strtotime($dia));
        $fim = date('Ymd', strtotime($dia . ' +1 day'));
        array_push($l, 'BEGIN:VEVENT', 'UID:tutor-enem-' . $ini . '@tutor-enem.local', 'DTSTAMP:' . $agora,
            'DTSTART;VALUE=DATE:' . $ini, 'DTEND;VALUE=DATE:' . $fim, 'SUMMARY:' . ics_escapar($r['titulo']),
            'DESCRIPTION:' . ics_escapar($r['descricao']), 'TRANSP:TRANSPARENT', 'END:VEVENT');
    }
    $l[] = 'END:VCALENDAR';
    return implode("\r\n", array_map('ics_dobrar', $l)) . "\r\n";
}
