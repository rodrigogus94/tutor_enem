<?php
declare(strict_types=1);

/** Carrega o arquivo no banco já aberto. Devolve [habilidades, questões] gravadas. Lança exceção se o arquivo estiver errado. */
function carregar_questoes(PDO $pdo, array $dados): array
{
    if (($dados['versao'] ?? null) !== 1 || !is_array($dados['habilidades'] ?? null) || !is_array($dados['questoes'] ?? null)) {
        throw new RuntimeException('o arquivo de questões está fora do formato esperado (versao 1)');
    }
    $pdo->beginTransaction();
    try {
        $temH = $pdo->prepare('SELECT 1 FROM matriz_habilidades WHERE chave = :k');
        $insH = $pdo->prepare('INSERT INTO matriz_habilidades (chave, area, codigo, competencia, descricao) VALUES (:k, :a, :c, :p, :d)');
        $updH = $pdo->prepare('UPDATE matriz_habilidades SET area = :a, codigo = :c, competencia = :p, descricao = :d WHERE chave = :k');
        foreach ($dados['habilidades'] as $h) {
            if (!preg_match('/^(MT|LC|CN|CH)-H\d{1,2}$/', (string) ($h['chave'] ?? ''))) {
                throw new RuntimeException('habilidade com chave inválida: ' . json_encode($h['chave'] ?? null));
            }
            $temH->execute([':k' => $h['chave']]);
            $par = [':k' => $h['chave'], ':a' => (string) $h['area'], ':c' => (string) $h['codigo'],
                    ':p' => isset($h['competencia']) ? (int) $h['competencia'] : null, ':d' => (string) $h['descricao']];
            ($temH->fetchColumn() !== false ? $updH : $insH)->execute($par);
        }
        $temQ = $pdo->prepare('SELECT 1 FROM questoes WHERE id = :i');
        $insQ = $pdo->prepare('INSERT INTO questoes (id, area, ano, numero, gabarito, habilidade, imagem, link_prova) VALUES (:i, :a, :y, :n, :g, :h, :m, :l)');
        $updQ = $pdo->prepare('UPDATE questoes SET area = :a, ano = :y, numero = :n, gabarito = :g, habilidade = :h, imagem = :m, link_prova = :l WHERE id = :i');
        foreach ($dados['questoes'] as $q) {
            $arq = (string) ($q['imagem'] ?? '');
            if (!preg_match('/^[A-Za-z0-9_.-]{1,100}$/', $arq) || !in_array($q['gabarito'] ?? '', ['A', 'B', 'C', 'D', 'E'], true)) {
                throw new RuntimeException('questão inválida: ' . json_encode($q['id'] ?? null));
            }
            $link = isset($q['link_prova']) && preg_match('#^https://#', (string) $q['link_prova']) ? (string) $q['link_prova'] : null;
            $temQ->execute([':i' => (int) $q['id']]);
            ($temQ->fetchColumn() !== false ? $updQ : $insQ)->execute([':i' => (int) $q['id'], ':a' => (string) $q['area'], ':y' => (int) $q['ano'],
                ':n' => (int) $q['numero'], ':g' => (string) $q['gabarito'], ':h' => (string) $q['habilidade'], ':m' => $arq, ':l' => $link]);
        }
        $pdo->commit();
    } catch (Throwable $e) {
        if ($pdo->inTransaction()) {
            $pdo->rollBack();
        }
        throw $e;
    }
    return [count($dados['habilidades']), count($dados['questoes'])];
}
