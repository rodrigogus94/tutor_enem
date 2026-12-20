<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';

/**
 * Gerência das contas de ALUNO (quem entrou pelo Google), pela administração.
 * Só o e-mail é mostrado. Contas de administração nunca aparecem aqui e nunca são apagadas por aqui.
 */

/** Contas de aluno, da mais nova para a mais antiga. @return list<array{id:int, email:string}> */
function contas_lista(): array
{
    $linhas = db()->query("SELECT id, email FROM usuarios WHERE papel = 'aluno' ORDER BY id DESC")->fetchAll();
    return array_map(fn ($l) => ['id' => (int) $l['id'], 'email' => (string) $l['email']], $linhas);
}

/** Uma conta de aluno pelo id (ou null, inclusive se for de administração). */
function conta_aluno(int $id): ?array
{
    $st = db()->prepare("SELECT id, email FROM usuarios WHERE id = :id AND papel = 'aluno'");
    $st->execute([':id' => $id]);
    $l = $st->fetch();
    return $l ? ['id' => (int) $l['id'], 'email' => (string) $l['email']] : null;
}

/** Apaga a conta de aluno e todo o progresso dela. Retorna false se não existe (ou não é de aluno). */
function excluir_conta_aluno(int $id): bool
{
    $pdo = db();
    $pdo->beginTransaction();
    try {
        $pdo->prepare('DELETE FROM progresso WHERE usuario_id = :id')->execute([':id' => $id]);
        $pdo->prepare('DELETE FROM chat_mensagens WHERE usuario_id = :id')->execute([':id' => $id]);
        $pdo->prepare('DELETE FROM cronogramas WHERE usuario_id = :id')->execute([':id' => $id]);
        try {
            $pdo->prepare('DELETE FROM respostas_questoes WHERE usuario_id = :id')->execute([':id' => $id]);
        } catch (Throwable $e) {      // banco sem as tabelas de questões (ainda não migrado): nada a apagar
        }
        $del = $pdo->prepare("DELETE FROM usuarios WHERE id = :id AND papel = 'aluno'");
        $del->execute([':id' => $id]);
        $ok = $del->rowCount() > 0;
        $pdo->commit();
        return $ok;
    } catch (Throwable $e) {
        $pdo->rollBack();
        throw $e;
    }
}
