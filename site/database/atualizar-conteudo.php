<?php
declare(strict_types=1);

/**
 * Atualiza o CONTEÚDO de um banco que já existe (somente linha de comando), a partir de `database/semente.json`.
 * Não apaga nada e não mexe em contas nem em progresso.
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/atualizar-conteudo.php [--db=C:/caminho/banco.sqlite] [--simular] [--sobrescrever]
 *
 * O que faz:
 *   - cria os assuntos e as aulas (vídeos) que a semente tem e o banco ainda não tem;
 *   - preenche o texto de apoio dos assuntos que estão sem texto;
 *   - com --sobrescrever, também troca nome, descrição, texto e ordem dos assuntos que já existem pelos da semente
 *     (use quando você quer que a semente valha mais do que o que foi editado no painel de administração).
 * Aulas que já existem (mesmo assunto e mesmo vídeo) nunca são alteradas: quem as publicou ou despublicou pelo painel mantém a escolha.
 * Com --simular, mostra o que mudaria e não grava nada. Pode rodar quantas vezes quiser.
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}
$opcoes = getopt('', ['db::', 'semente::', 'simular', 'sobrescrever']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}
$simular = array_key_exists('simular', $opcoes);
$sobrescrever = array_key_exists('sobrescrever', $opcoes);

require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';

function parar(string $mensagem, int $codigo = 1): never
{
    fwrite(STDERR, $mensagem . "\n");
    exit($codigo);
}

$caminho = (string) ($opcoes['semente'] ?? (__DIR__ . '/semente.json'));
$json = is_file($caminho) ? file_get_contents($caminho) : false;
$semente = $json === false ? null : json_decode($json, true);
if (!is_array($semente) || ($semente['versao'] ?? null) !== 1 || !is_array($semente['assuntos'] ?? null) || !is_array($semente['aulas'] ?? null)) {
    parar("Não encontrei uma semente válida ($caminho).\nGere com: python scripts/export_site_seed.py");
}

$dsn = (string) config('db_dsn');
if (str_starts_with($dsn, 'sqlite:') && !is_file(substr($dsn, 7))) {
    parar('O banco ainda não existe (' . substr($dsn, 7) . "). Para criar um banco novo use database/instalar.php.");
}
$pdo = db();
try {
    $temTexto = $pdo->query('SELECT texto FROM assuntos LIMIT 1') !== false;
} catch (Throwable) {
    $temTexto = false;
}
if (!$temTexto) {
    parar("O banco ainda não tem a coluna do texto de apoio. Rode antes: php database/migrar.php");
}

$agora = time();
$n = ['assuntos_novos' => 0, 'aulas_novas' => 0, 'textos_preenchidos' => 0, 'assuntos_atualizados' => 0, 'diferentes_mantidos' => 0];
$pdo->beginTransaction();
try {
    $areaId = [];
    $areaPorSigla = [];
    foreach ($pdo->query('SELECT id, slug, sigla_matriz FROM areas')->fetchAll() as $a) {
        $areaId[$a['slug']] = (int) $a['id'];
        if (!empty($a['sigla_matriz'])) {
            $areaPorSigla[$a['sigla_matriz']] = (int) $a['id'];
        }
    }
    $habPorCodigo = [];                                   // [area_id][codigo] => id
    foreach ($pdo->query('SELECT id, area_id, codigo FROM habilidades')->fetchAll() as $h) {
        $habPorCodigo[(int) $h['area_id']][$h['codigo']] = (int) $h['id'];
    }
    $descHab = [];                                        // textos das habilidades da semente (para criar as que faltarem)
    foreach ($semente['habilidades'] ?? [] as $hb) {
        $descHab[$hb['codigo']] = $hb;
    }

    $stBusca = $pdo->prepare('SELECT id, nome, descricao, texto, ordem FROM assuntos WHERE area_id = :a AND slug = :s');
    $stNovo = $pdo->prepare('INSERT INTO assuntos (area_id, slug, nome, descricao, texto, ordem) VALUES (:a, :s, :n, :d, :t, :o)');
    $stTexto = $pdo->prepare('UPDATE assuntos SET texto = :t WHERE id = :id');
    $stTudo = $pdo->prepare('UPDATE assuntos SET nome = :n, descricao = :d, texto = :t, ordem = :o WHERE id = :id');
    $stLigaH = $pdo->prepare('INSERT INTO assunto_habilidade (assunto_id, habilidade_id) VALUES (:a, :h)');
    $stLigaC = $pdo->prepare('INSERT INTO assunto_competencia_redacao (assunto_id, numero, titulo) VALUES (:a, :n, :t)');
    $stHabNova = $pdo->prepare('INSERT INTO habilidades (area_id, codigo, competencia, descricao) VALUES (:a, :c, :k, :d)');

    $assuntoId = [];
    foreach ($semente['assuntos'] as $s) {
        if (!isset($areaId[$s['area']])) {
            throw new RuntimeException("A área {$s['area']} do assunto {$s['slug']} não existe neste banco.");
        }
        $aid = $areaId[$s['area']];
        $stBusca->execute([':a' => $aid, ':s' => $s['slug']]);
        $atual = $stBusca->fetch();
        $texto = $s['texto'] ?? null;
        if ($atual === false) {
            $stNovo->execute([':a' => $aid, ':s' => $s['slug'], ':n' => $s['nome'], ':d' => $s['descricao'], ':t' => $texto, ':o' => (int) $s['ordem']]);
            $id = (int) $pdo->lastInsertId();
            $n['assuntos_novos']++;
            foreach ($s['habilidades'] ?? [] as $codigo) {
                if (!isset($habPorCodigo[$aid][$codigo])) {
                    if (!isset($descHab[$codigo])) {
                        throw new RuntimeException("Habilidade $codigo do assunto {$s['slug']} não está no banco nem na semente.");
                    }
                    $hb = $descHab[$codigo];
                    $stHabNova->execute([':a' => $aid, ':c' => $codigo, ':k' => $hb['competencia'] ?? null, ':d' => $hb['descricao']]);
                    $habPorCodigo[$aid][$codigo] = (int) $pdo->lastInsertId();
                }
                $stLigaH->execute([':a' => $id, ':h' => $habPorCodigo[$aid][$codigo]]);
            }
            foreach ($s['competencias_redacao'] ?? [] as $c) {
                $stLigaC->execute([':a' => $id, ':n' => (int) $c['numero'], ':t' => $c['titulo']]);
            }
        } else {
            $id = (int) $atual['id'];
            $mudou = $atual['nome'] !== $s['nome'] || (string) $atual['descricao'] !== (string) $s['descricao']
                || (string) $atual['texto'] !== (string) $texto || (int) $atual['ordem'] !== (int) $s['ordem'];
            if ($sobrescrever && $mudou) {
                $stTudo->execute([':n' => $s['nome'], ':d' => $s['descricao'], ':t' => $texto, ':o' => (int) $s['ordem'], ':id' => $id]);
                $n['assuntos_atualizados']++;
            } elseif (trim((string) $atual['texto']) === '' && $texto !== null && trim($texto) !== '') {
                $stTexto->execute([':t' => $texto, ':id' => $id]);
                $n['textos_preenchidos']++;
            } elseif ($mudou) {
                $n['diferentes_mantidos']++;
            }
        }
        $assuntoId[$s['area'] . '/' . $s['slug']] = $id;
    }

    $stTem = $pdo->prepare('SELECT 1 FROM aulas WHERE assunto_id = :a AND youtube_id = :y');
    $stAula = $pdo->prepare(
        'INSERT INTO aulas (area_id, assunto_id, titulo, youtube_id, inicio_seg, duracao_min, canal, titulo_video, revisada,
                            ordem, publicada, criado_em, atualizado_em)
         VALUES (:area, :ass, :t, :y, :i, :d, :c, :tv, :r, :o, :p, :agora, :agora2)'
    );
    foreach ($semente['aulas'] as $au) {
        $chave = $au['area'] . '/' . $au['assunto'];
        if (!isset($assuntoId[$chave])) {
            throw new RuntimeException("A aula '{$au['titulo']}' aponta para um assunto que não existe: $chave");
        }
        $stTem->execute([':a' => $assuntoId[$chave], ':y' => $au['youtube_id']]);
        if ($stTem->fetchColumn() !== false) {
            continue;
        }
        $stAula->execute([
            ':area' => $areaId[$au['area']], ':ass' => $assuntoId[$chave], ':t' => $au['titulo'], ':y' => $au['youtube_id'],
            ':i' => (int) ($au['inicio_seg'] ?? 0), ':d' => $au['duracao_min'] ?? null, ':c' => $au['canal'] ?? null,
            ':tv' => $au['titulo_video'] ?? null, ':r' => !empty($au['revisada']) ? 1 : 0, ':o' => (int) $au['ordem'],
            ':p' => !empty($au['publicada']) ? 1 : 0, ':agora' => $agora, ':agora2' => $agora,
        ]);
        $n['aulas_novas']++;
    }

    if ($simular) {
        $pdo->rollBack();
    } else {
        $pdo->commit();
    }
} catch (Throwable $e) {
    if ($pdo->inTransaction()) {
        $pdo->rollBack();
    }
    parar('Falha ao atualizar o conteúdo (nada foi alterado): ' . $e->getMessage());
}

echo ($simular ? "SIMULAÇÃO (nada foi gravado)\n" : "Conteúdo atualizado.\n");
echo "  assuntos novos:          {$n['assuntos_novos']}\n";
echo "  aulas novas:             {$n['aulas_novas']}\n";
echo "  textos de apoio criados: {$n['textos_preenchidos']}\n";
echo "  assuntos atualizados:    {$n['assuntos_atualizados']}\n";
if ($n['diferentes_mantidos'] > 0) {
    echo "  {$n['diferentes_mantidos']} assunto(s) diferem da semente e foram mantidos como estão (use --sobrescrever para trocar).\n";
}
