<?php
declare(strict_types=1);

require_once __DIR__ . '/ia.php';
require_once __DIR__ . '/progresso.php';

/**
 * Cronograma de estudo até o Enem (D40). O serviço de IA monta o plano (as datas são calculadas pelo código; a IA só decide
 * as prioridades a partir do objetivo do aluno) e o site o guarda, mostra, põe no calendário e exporta para a agenda.
 * Um cronograma por aluno: gerar de novo substitui o anterior.
 */

const CRON_TIPOS = ['aula', 'revisao', 'redacao', 'simulado', 'provao', 'descanso', 'enem'];
const CRON_FASES = ['conteudo', 'revisao', 'final'];
const CRON_TIPO_ROTULO = ['aula' => 'Aula', 'revisao' => 'Revisão', 'redacao' => 'Redação', 'simulado' => 'Simulado', 'provao' => 'Provão',
                          'descanso' => 'Descanso', 'enem' => 'Enem'];
const CRON_FASE_ROTULO = ['conteudo' => 'Conteúdo', 'revisao' => 'Revisão e prática', 'final' => 'Reta final'];

function cron_disponivel(): bool
{
    return ia_configurada() && ia_usuario_id() !== null;
}

function cron_data_enem_padrao(): string
{
    return data_valida_cron((string) config('cronograma_data_enem')) ?? '2027-11-07';
}

function data_valida_cron(string $s): ?string
{
    if (preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $s, $m) !== 1) {
        return null;
    }
    return checkdate((int) $m[2], (int) $m[3], (int) $m[1]) ? $s : null;
}

/** Assuntos que o aluno já terminou: todas as aulas publicadas do assunto concluídas. @return list<string> slugs */
function cron_assuntos_concluidos(int $uid): array
{
    $st = db()->prepare("SELECT s.slug FROM assuntos s
        WHERE EXISTS (SELECT 1 FROM aulas a WHERE a.assunto_id = s.id AND a.publicada = 1)
          AND NOT EXISTS (SELECT 1 FROM aulas a WHERE a.assunto_id = s.id AND a.publicada = 1
                          AND a.id NOT IN (SELECT aula_id FROM progresso p WHERE p.usuario_id = :u AND p.status = 'concluida'))");
    $st->execute([':u' => $uid]);
    return array_map('strval', $st->fetchAll(PDO::FETCH_COLUMN));
}

/** slug do assunto => id da primeira aula publicada (para o link do cronograma). */
function cron_aula_por_assunto(): array
{
    static $mapa = null;
    if ($mapa === null) {
        $mapa = db()->query("SELECT s.slug, MIN(a.id) FROM assuntos s JOIN aulas a ON a.assunto_id = s.id AND a.publicada = 1 GROUP BY s.slug")
            ->fetchAll(PDO::FETCH_KEY_PAIR);
    }
    return $mapa;
}

/** Confere a resposta do serviço antes de guardar (nada vindo de fora vai direto para o banco). Retorna o plano limpo ou null. */
function cron_validar(array $r): ?array
{
    if (($r['tipo'] ?? '') !== 'cronograma' || !is_array($r['dias'] ?? null) || count($r['dias']) > 700) {
        return null;
    }
    $txt = static fn ($v, int $max): string => mb_substr(trim((string) preg_replace('/\s+/u', ' ', (string) $v)), 0, $max);
    $dias = [];
    foreach ($r['dias'] as $d) {
        $data = is_array($d) ? data_valida_cron((string) ($d['data'] ?? '')) : null;
        if ($data === null || !in_array($d['fase'] ?? '', CRON_FASES, true) || !is_array($d['itens'] ?? null) || count($d['itens']) > 8) {
            return null;
        }
        $itens = [];
        foreach ($d['itens'] as $i) {
            if (!is_array($i) || !in_array($i['tipo'] ?? '', CRON_TIPOS, true)) {
                return null;
            }
            $itens[] = ['tipo' => (string) $i['tipo'], 'titulo' => $txt($i['titulo'] ?? '', 200), 'minutos' => max(0, min(1000, (int) ($i['minutos'] ?? 0))),
                        'assunto' => preg_match('/^[a-z0-9-]{1,80}$/', (string) ($i['assunto'] ?? '')) === 1 ? (string) $i['assunto'] : '',
                        'detalhe' => $txt($i['detalhe'] ?? '', 300)];
        }
        $dias[] = ['data' => $data, 'fase' => (string) $d['fase'], 'itens' => $itens];
    }
    if ($dias === []) {
        return null;
    }
    $lista = static fn ($v, int $max, int $n): array => array_slice(array_values(array_filter(array_map(static fn ($x) => $txt($x, $max), is_array($v) ? $v : []))), 0, $n);
    $est = [];
    foreach (is_array($r['estatisticas'] ?? null) ? $r['estatisticas'] : [] as $k => $v) {
        if (is_string($k) && is_numeric($v)) {
            $est[$k] = $v + 0;
        }
    }
    return ['dias' => $dias, 'origem' => ($r['origem'] ?? '') === 'ia' ? 'ia' : 'padrao', 'rotulo' => $txt($r['rotulo'] ?? '', 300),
            'resumo' => $txt($r['resumo'] ?? '', 600), 'dicas' => $lista($r['dicas'] ?? [], 200, 4), 'avisos' => $lista($r['avisos'] ?? [], 600, 6), 'estatisticas' => $est];
}

function cron_salvar(int $uid, string $inicio, string $fim, array $config, array $plano): void
{
    $pdo = db();
    $pdo->beginTransaction();
    try {
        $pdo->prepare('DELETE FROM cronogramas WHERE usuario_id = :u')->execute([':u' => $uid]);
        $pdo->prepare('INSERT INTO cronogramas (usuario_id, criado_em, inicio, fim, config, origem, rotulo, resumo, dicas, avisos, estatisticas, dias)
                       VALUES (:u, :t, :i, :f, :c, :o, :ro, :re, :di, :av, :es, :d)')->execute([
            ':u' => $uid, ':t' => time(), ':i' => $inicio, ':f' => $fim, ':c' => json_encode($config, JSON_UNESCAPED_UNICODE),
            ':o' => $plano['origem'], ':ro' => $plano['rotulo'], ':re' => $plano['resumo'],
            ':di' => json_encode($plano['dicas'], JSON_UNESCAPED_UNICODE), ':av' => json_encode($plano['avisos'], JSON_UNESCAPED_UNICODE),
            ':es' => json_encode($plano['estatisticas']), ':d' => json_encode($plano['dias'], JSON_UNESCAPED_UNICODE)]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        throw $e;
    }
}

function cron_apagar(int $uid): bool
{
    $st = db()->prepare('DELETE FROM cronogramas WHERE usuario_id = :u');
    $st->execute([':u' => $uid]);
    return $st->rowCount() > 0;
}

/** O cronograma do aluno (ou null). Os campos JSON já vêm decodificados. */
function cron_atual(int $uid): ?array
{
    static $cache = [];
    if (array_key_exists($uid, $cache)) {
        return $cache[$uid];
    }
    $st = db()->prepare('SELECT * FROM cronogramas WHERE usuario_id = :u');
    $st->execute([':u' => $uid]);
    $l = $st->fetch();
    if (!$l) {
        return $cache[$uid] = null;
    }
    foreach (['config', 'dicas', 'avisos', 'estatisticas', 'dias'] as $c) {
        $l[$c] = json_decode((string) $l[$c], true) ?: [];
    }
    return $cache[$uid] = $l;
}

/**
 * Eventos do cronograma do aluno por dia, no formato do calendário.
 * @return array<string, list<array>>
 */
function cron_eventos(string $de, string $ate): array
{
    $uid = ia_usuario_id();
    $plano = $uid === null ? null : cron_atual($uid);
    if ($plano === null) {
        return [];
    }
    $feitos = array_flip(cron_assuntos_concluidos($uid));
    $aulas = cron_aula_por_assunto();
    $ev = [];
    foreach ($plano['dias'] as $d) {
        if ($d['data'] < $de || $d['data'] > $ate) {
            continue;
        }
        foreach ($d['itens'] as $i) {
            $slug = (string) ($i['assunto'] ?? '');
            $feito = $i['tipo'] === 'aula' && isset($feitos[$slug]);
            $ev[$d['data']][] = ['tipo' => 'cron', 'rotulo' => (string) $i['titulo'], 'detalhe' => (CRON_TIPO_ROTULO[$i['tipo']] ?? '') . ($i['detalhe'] !== '' ? ': ' . $i['detalhe'] : ''),
                                 'minutos' => $i['minutos'] > 0 ? $i['minutos'] : null, 'feito' => $feito,
                                 'link' => ($slug !== '' && isset($aulas[$slug])) ? u('aula.php?id=' . (int) $aulas[$slug]) : null];
        }
    }
    return $ev;
}
