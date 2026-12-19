<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/**
 * Grava o progresso do aluno (modo de aluno único). Só aceita POST com token CSRF.
 * Volta para a aula; nada é mostrado aqui.
 */
exigir_post();
iniciar_sessao(true);
if (!progresso_ativo()) {
    http_response_code(404);
    exit('Não disponível.');
}
csrf_exigir();

$aulaId = filter_var($_POST['aula_id'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]);
$status = (string) ($_POST['status'] ?? '');
$aula = $aulaId === false ? null : obter_aula((int) $aulaId, true);
if ($aula === null || !in_array($status, ['andamento', 'concluida', 'nova'], true)) {
    http_response_code(400);
    exit('Pedido inválido.');
}

$final = marcar_progresso((int) $aula['id'], $status);
flash('ok', match ($final) {
    'concluida' => 'Aula marcada como concluída.',
    'andamento' => 'Aula marcada como em andamento.',
    default     => 'A marcação da aula foi removida.',
});
redirecionar('aula.php?id=' . (int) $aula['id']);
