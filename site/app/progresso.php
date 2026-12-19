<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';

/**
 * Progresso do aluno nas aulas. Modo de aluno único (config 'aluno_unico'): um aluno por instalação,
 * sem conta. Em hospedagem pública esse modo fica desligado e nada disto é mostrado nem gravado.
 */

function aluno_unico(): bool
{
    return (bool) config('aluno_unico', true);
}

/**
 * De quem é o progresso desta visita: de quem entrou como aluno (Google ou e-mail e senha), senão do aluno local (0).
 * Administrador e visitante sem login usam o aluno local, para o dono do computador não "perder" o progresso ao entrar no admin.
 */
function usuario_progresso_id(): int
{
    if (isset($GLOBALS['tutor_progresso_usuario'])) {   // usado só pelos scripts de linha de comando (lembretes)
        return (int) $GLOBALS['tutor_progresso_usuario'];
    }
    $u = usuario_atual();
    return ($u !== null && $u['papel'] === 'aluno') ? (int) $u['id'] : 0;
}

/** O progresso existe quando é uma instalação local (aluno único) ou quando a pessoa entrou pelo Google. */
function progresso_ativo(): bool
{
    return aluno_unico() || usuario_progresso_id() > 0;
}

/** Status da aula para o aluno: 'nova', 'andamento' ou 'concluida'. */
function status_aula(int $aulaId): string
{
    if (!progresso_ativo()) {
        return 'nova';
    }
    $st = db()->prepare('SELECT status FROM progresso WHERE usuario_id = :u AND aula_id = :a');
    $st->execute([':u' => usuario_progresso_id(), ':a' => $aulaId]);
    $s = $st->fetchColumn();
    return $s === false ? 'nova' : (string) $s;
}

/** Mapa aula_id => status (uma consulta só, para listas). */
function status_das_aulas(): array
{
    if (!progresso_ativo()) {
        return [];
    }
    $st = db()->prepare('SELECT aula_id, status FROM progresso WHERE usuario_id = :u');
    $st->execute([':u' => usuario_progresso_id()]);
    return $st->fetchAll(PDO::FETCH_KEY_PAIR);
}

/** Grava o status. 'andamento' nunca rebaixa uma aula já concluída. Retorna o status final. */
function marcar_progresso(int $aulaId, string $status): string
{
    if (!progresso_ativo() || !in_array($status, ['andamento', 'concluida', 'nova'], true)) {
        return 'nova';
    }
    $pdo = db();
    if ($status === 'nova') {
        $pdo->prepare('DELETE FROM progresso WHERE usuario_id = :u AND aula_id = :a')->execute([':u' => usuario_progresso_id(), ':a' => $aulaId]);
        return 'nova';
    }
    $atual = status_aula($aulaId);
    if ($status === 'andamento' && $atual === 'concluida') {
        return 'concluida';
    }
    $agora = time();
    if ($atual === 'nova') {
        $pdo->prepare('INSERT INTO progresso (usuario_id, aula_id, status, atualizado_em) VALUES (:u, :a, :s, :t)')
            ->execute([':u' => usuario_progresso_id(), ':a' => $aulaId, ':s' => $status, ':t' => $agora]);
    } else {
        $pdo->prepare('UPDATE progresso SET status = :s, atualizado_em = :t WHERE usuario_id = :u AND aula_id = :a')
            ->execute([':u' => usuario_progresso_id(), ':a' => $aulaId, ':s' => $status, ':t' => $agora]);
    }
    return $status;
}

/** Por área: total de aulas publicadas e quantas concluídas. @return array<int, array{total:int, feitas:int}> */
function progresso_por_area(): array
{
    $sql = "SELECT a.area_id, COUNT(*) AS total,
                   SUM(CASE WHEN p.status = 'concluida' THEN 1 ELSE 0 END) AS feitas
              FROM aulas a LEFT JOIN progresso p ON p.aula_id = a.id AND p.usuario_id = :u
             WHERE a.publicada = 1 GROUP BY a.area_id";
    $out = [];
    $st = db()->prepare($sql);
    $st->execute([':u' => usuario_progresso_id()]);
    foreach ($st->fetchAll() as $r) {
        $out[(int) $r['area_id']] = ['total' => (int) $r['total'], 'feitas' => (int) ($r['feitas'] ?? 0)];
    }
    return progresso_ativo() ? $out : array_map(fn ($x) => ['total' => $x['total'], 'feitas' => 0], $out);
}

/** A aula para "Continuar": a última em andamento; senão, a primeira não concluída pela ordem de estudo. */
function aula_para_continuar(): ?array
{
    $pdo = db();
    if (progresso_ativo()) {
        $u = usuario_progresso_id();
        $st = $pdo->prepare("SELECT p.aula_id FROM progresso p JOIN aulas a ON a.id = p.aula_id
                              WHERE p.usuario_id = :u AND p.status = 'andamento' AND a.publicada = 1
                           ORDER BY p.atualizado_em DESC LIMIT 1");
        $st->execute([':u' => $u]);
        $id = $st->fetchColumn();
        if ($id) {
            return obter_aula((int) $id, true);
        }
        $st = $pdo->prepare("SELECT a.id FROM aulas a JOIN areas ar ON ar.id = a.area_id JOIN assuntos s ON s.id = a.assunto_id
                              LEFT JOIN progresso p ON p.aula_id = a.id AND p.usuario_id = :u
                             WHERE a.publicada = 1 AND (p.status IS NULL OR p.status <> 'concluida')
                          ORDER BY ar.ordem, s.ordem, a.ordem, a.id LIMIT 1");
        $st->execute([':u' => $u]);
        $id = $st->fetchColumn();
        return $id ? obter_aula((int) $id, true) : null;
    }
    return primeira_aula_publicada();
}

/**
 * Aulas concluídas em um período, por dia (data local). Só no modo de aluno único.
 * @return array<string, list<array{id:int, titulo:string, assunto:string}>>
 */
function aulas_concluidas_entre(string $de, string $ate): array
{
    if (!progresso_ativo()) {
        return [];
    }
    $ini = (int) strtotime($de . ' 00:00:00');
    $fim = (int) strtotime($ate . ' 23:59:59');
    $st = db()->prepare("SELECT a.id, a.titulo, s.nome AS assunto, p.atualizado_em
                           FROM progresso p JOIN aulas a ON a.id = p.aula_id JOIN assuntos s ON s.id = a.assunto_id
                          WHERE p.usuario_id = :u AND p.status = 'concluida' AND p.atualizado_em BETWEEN :i AND :f ORDER BY p.atualizado_em");
    $st->execute([':u' => usuario_progresso_id(), ':i' => $ini, ':f' => $fim]);
    $out = [];
    foreach ($st->fetchAll() as $r) {
        $out[date('Y-m-d', (int) $r['atualizado_em'])][] = ['id' => (int) $r['id'], 'titulo' => (string) $r['titulo'], 'assunto' => (string) $r['assunto']];
    }
    return $out;
}
