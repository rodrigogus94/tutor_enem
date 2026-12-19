<?php
declare(strict_types=1);

/**
 * Pequenos auxiliares de apresentação. Não há dados fictícios: tudo o que as páginas mostram vem do banco
 * do site (áreas, assuntos, aulas, progresso) ou, só para leitura, do banco do app de questões (integracao.php).
 */

/** Rótulo e classe de um status de aula do aluno. */
function status_rotulo(string $status): array
{
    return match ($status) {
        'concluida' => ['Concluída', 'chip--ok'],
        'andamento' => ['Em andamento', 'chip--aviso'],
        default     => ['Nova', ''],
    };
}

/** 2026-12-18 -> 18/12/2026 */
function data_br(string $iso): string
{
    $d = DateTimeImmutable::createFromFormat('Y-m-d', substr($iso, 0, 10));
    return $d ? $d->format('d/m/Y') : $iso;
}

/** "Segunda-feira, 21/12" a partir de uma data ISO. */
function dia_semana_br(string $iso): string
{
    static $nomes = ['domingo', 'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado'];
    $d = DateTimeImmutable::createFromFormat('Y-m-d', substr($iso, 0, 10));
    return $d ? ucfirst($nomes[(int) $d->format('w')]) . ', ' . $d->format('d/m') : $iso;
}

function minutos_rotulo(?int $min): string
{
    return $min === null ? 'duração não informada' : $min . ' min';
}
