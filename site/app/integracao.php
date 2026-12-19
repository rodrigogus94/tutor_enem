<?php
declare(strict_types=1);

/**
 * Leitura (somente leitura) do banco do app de questões (Python), para o painel mostrar o plano de estudo e os
 * provões do aluno sem repetir dados. Se o arquivo não existir ou der qualquer erro, as seções somem: o site
 * funciona sozinho. Nada é gravado nesse banco.
 */

function app_db(): ?PDO
{
    // Em instalação pública (aluno único desligado) o banco do app é do dono do computador: nunca é lido nem mostrado.
    if (!aluno_unico()) {
        return null;
    }
    static $pdo = false;
    if ($pdo !== false) {
        return $pdo;
    }
    $pdo = null;
    $arquivo = (string) config('app_db');
    if ($arquivo === '' || !is_file($arquivo)) {
        return null;
    }
    try {
        // 1 = SQLITE_OPEN_READONLY: o PHP não consegue alterar o banco do outro app.
        $pdo = new PDO('sqlite:' . $arquivo, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::SQLITE_ATTR_OPEN_FLAGS => 1,
        ]);
        $pdo->query('SELECT 1 FROM study_plan LIMIT 1');   // confere se é mesmo o banco do tutor
    } catch (Throwable $e) {
        $pdo = null;
    }
    return $pdo;
}

/**
 * Plano de estudo gravado no app de questões entre duas datas (YYYY-MM-DD, inclusive), agrupado por data.
 * @return array<string, array{revisao:int, itens:list<array{codigo:string, descricao:string, tipo:string, quantidade:int, minutos:int, feito:bool}>}>
 */
function plano_entre(string $de, string $ate): array
{
    $pdo = app_db();
    if ($pdo === null) {
        return [];
    }
    try {
        $st = $pdo->prepare('SELECT p.data, p.tipo, p.quantidade, p.duracao_min, p.feito, s.codigo, s.descricao
                               FROM study_plan p LEFT JOIN skills s ON s.id = p.skill_id
                              WHERE p.data BETWEEN :a AND :b ORDER BY p.data, p.id');
        $st->execute([':a' => $de, ':b' => $ate]);
        $plano = [];
        foreach ($st->fetchAll() as $r) {
            $d = (string) $r['data'];
            $plano[$d] ??= ['revisao' => 0, 'itens' => []];
            if ($r['tipo'] === 'revisao') {
                $plano[$d]['revisao'] += (int) $r['quantidade'];
                continue;
            }
            $plano[$d]['itens'][] = [
                'codigo' => (string) ($r['codigo'] ?? ''), 'descricao' => (string) ($r['descricao'] ?? ''),
                'tipo' => (string) $r['tipo'], 'quantidade' => (int) $r['quantidade'],
                'minutos' => (int) $r['duracao_min'], 'feito' => (int) $r['feito'] === 1,
            ];
        }
        return $plano;
    } catch (Throwable $e) {
        return [];
    }
}

/** Plano de estudo (app de questões) dos próximos dias, a partir de hoje. */
function plano_proximos_dias(int $dias = 3): array
{
    return plano_entre(date('Y-m-d'), date('Y-m-d', strtotime('+' . max(0, $dias - 1) . ' days')));
}

/** Provões encerrados entre duas datas (YYYY-MM-DD, inclusive): data, modo, acertos e questões de Matemática. */
function provoes_entre(string $de, string $ate): array
{
    $pdo = app_db();
    if ($pdo === null) {
        return [];
    }
    try {
        $st = $pdo->prepare('SELECT id, modo, data, ano, nota_por_area FROM mock_exams
                              WHERE fim IS NOT NULL AND data BETWEEN :a AND :b ORDER BY data, id');
        $st->execute([':a' => $de, ':b' => $ate]);
        $out = [];
        foreach ($st->fetchAll() as $r) {
            $rel = json_decode((string) $r['nota_por_area'], true)['MT'] ?? null;
            if (is_array($rel)) {
                $out[] = ['data' => (string) $r['data'], 'modo' => (string) $r['modo'], 'acertos' => (int) ($rel['acertos'] ?? 0),
                          'questoes' => (int) ($rel['questoes'] ?? 0), 'em_branco' => (int) ($rel['em_branco'] ?? 0)];
            }
        }
        return $out;
    } catch (Throwable $e) {
        return [];
    }
}

/** Últimos provões encerrados: data, modo, % de acertos e número de questões. */
function provoes_recentes(int $limite = 5): array
{
    $pdo = app_db();
    if ($pdo === null) {
        return [];
    }
    try {
        $st = $pdo->prepare('SELECT id, modo, data, ano, nota_por_area FROM mock_exams WHERE fim IS NOT NULL ORDER BY id DESC LIMIT :n');
        $st->bindValue(':n', $limite, PDO::PARAM_INT);
        $st->execute();
        $out = [];
        foreach ($st->fetchAll() as $r) {
            $rel = json_decode((string) $r['nota_por_area'], true)['MT'] ?? null;
            if (!is_array($rel)) {
                continue;
            }
            $out[] = ['data' => (string) $r['data'], 'modo' => (string) $r['modo'], 'ano' => $r['ano'] === null ? null : (int) $r['ano'],
                      'nota_pct' => (float) ($rel['nota_pct'] ?? 0), 'acertos' => (int) ($rel['acertos'] ?? 0),
                      'questoes' => (int) ($rel['questoes'] ?? 0), 'em_branco' => (int) ($rel['em_branco'] ?? 0)];
        }
        return $out;
    } catch (Throwable $e) {
        return [];
    }
}

/** Resumo da prática de questões: total respondido e acerto nos últimos 7 dias. */
function pratica_resumo(): ?array
{
    $pdo = app_db();
    if ($pdo === null) {
        return null;
    }
    try {
        $total = (int) $pdo->query('SELECT COUNT(*) FROM attempts')->fetchColumn();
        $st = $pdo->prepare('SELECT COUNT(*) AS n, COALESCE(SUM(acertou), 0) AS ok FROM attempts WHERE substr(criado_em, 1, 10) >= :d');
        $st->execute([':d' => date('Y-m-d', strtotime('-6 days'))]);
        $r = $st->fetch();
        $habs = (int) $pdo->query('SELECT COUNT(*) FROM student_skill')->fetchColumn();
        return ['total' => $total, 'semana' => (int) $r['n'], 'acertos_semana' => (int) $r['ok'], 'habilidades_praticadas' => $habs];
    } catch (Throwable $e) {
        return null;
    }
}

/** Nome do tipo de provão como aparece na tela. */
function modo_provao_rotulo(string $modo): string
{
    return ['diagnostico' => 'Diagnóstico', 'oficial' => 'Provão oficial', 'montado' => 'Provão montado'][$modo] ?? ucfirst($modo);
}

/** "1 questão" / "3 questões". */
function questoes_rotulo(int $n): string
{
    return $n . ($n === 1 ? ' questão' : ' questões');
}

/** "Reforço" / "Prática" / "Explicação" para o rótulo do plano. */
function tipo_plano_rotulo(string $tipo): string
{
    return ['reforco' => 'reforço', 'pratica' => 'prática', 'explicacao' => 'explicação'][$tipo] ?? $tipo;
}
