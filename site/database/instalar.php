<?php
declare(strict_types=1);

/**
 * Instalador (somente linha de comando).
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/instalar.php
 *   php -d extension=pdo_sqlite -d extension=sqlite3 database/instalar.php --db=C:/caminho/teste.sqlite
 *   php ... database/instalar.php --semente=C:/caminho/outra-semente.json
 *
 * - Cria as tabelas e carrega o conteúdo de `database/semente.json`: áreas, assuntos, habilidades da Matriz,
 *   as ligações assunto-habilidade e as aulas (vídeos do YouTube, cada um dentro do seu assunto).
 * - A semente é gerada pelo projeto Python (`python scripts/export_site_seed.py`) a partir de
 *   `config/site_conteudo.yaml`. Não edite o JSON à mão.
 * - Cria o usuário administrador com uma senha ALEATÓRIA, mostrada uma única vez na tela.
 * - Se o banco já tem dados, não faz nada. Para recomeçar, apague o arquivo do banco por conta própria.
 * Para MySQL: defina TUTOR_DB_DSN, TUTOR_DB_USER e TUTOR_DB_PASS no ambiente e rode este mesmo script.
 */

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}

$opcoes = getopt('', ['db::', 'email::', 'semente::', 'questoes::']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}

require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';

function falhar(string $mensagem, int $codigo = 1): never
{
    fwrite(STDERR, $mensagem . "\n");
    exit($codigo);
}

/* ---------------------------------------------------------------- semente */

$caminhoSemente = (string) ($opcoes['semente'] ?? (__DIR__ . '/semente.json'));
$json = is_file($caminhoSemente) ? file_get_contents($caminhoSemente) : false;
if ($json === false) {
    falhar("Não encontrei a semente ($caminhoSemente).\nGere com: python scripts/export_site_seed.py");
}
$semente = json_decode($json, true);
if (!is_array($semente) || ($semente['versao'] ?? null) !== 1
    || !is_array($semente['areas'] ?? null) || !is_array($semente['assuntos'] ?? null) || !is_array($semente['aulas'] ?? null)) {
    falhar("A semente ($caminhoSemente) está fora do formato esperado (versao 1).");
}

/* ------------------------------------------------------------------ banco */

$dsn = (string) config('db_dsn');
if (str_starts_with($dsn, 'sqlite:')) {
    $arquivo = substr($dsn, 7);
    $pasta = dirname($arquivo);
    if (!is_dir($pasta) && !mkdir($pasta, 0775, true)) {
        falhar("Não consegui criar a pasta $pasta");
    }
    if (is_file($arquivo) && filesize($arquivo) > 0) {
        falhar("O banco já existe ($arquivo). Nada foi alterado.\nPara recomeçar, apague esse arquivo por conta própria e rode de novo.", 2);
    }
    $esquema = __DIR__ . '/esquema.sqlite.sql';
} else {
    $esquema = __DIR__ . '/esquema.mysql.sql';
}

$pdo = db();
$sql = file_get_contents($esquema);
if ($sql === false) {
    falhar("Não consegui ler $esquema");
}
foreach (array_filter(array_map('trim', explode(';', $sql))) as $comando) {
    // ignora trechos que são só comentários
    $semComentarios = trim(preg_replace('/^--.*$/m', '', $comando) ?? '');
    if ($semComentarios !== '') {
        $pdo->exec($semComentarios);
    }
}

/* ------------------------------------------------------------- carga */

$agora = time();
$pdo->beginTransaction();
try {
    // áreas
    $stArea = $pdo->prepare('INSERT INTO areas (slug, nome, ordem, sigla_matriz) VALUES (:s, :n, :o, :g)');
    $areaId = [];
    $areaPorSigla = [];
    foreach ($semente['areas'] as $a) {
        $stArea->execute([':s' => $a['slug'], ':n' => $a['nome'], ':o' => (int) $a['ordem'], ':g' => $a['sigla_matriz'] ?? null]);
        $areaId[$a['slug']] = (int) $pdo->lastInsertId();
        if (!empty($a['sigla_matriz'])) {
            $areaPorSigla[$a['sigla_matriz']] = $areaId[$a['slug']];
        }
    }

    // habilidades da Matriz (a semente traz só as áreas importadas no projeto)
    $stHab = $pdo->prepare('INSERT INTO habilidades (area_id, codigo, competencia, descricao) VALUES (:a, :c, :k, :d)');
    $habId = [];
    foreach ($semente['habilidades'] ?? [] as $hb) {
        if (!isset($areaPorSigla[$hb['area']])) {
            throw new RuntimeException("Habilidade {$hb['codigo']}: a área {$hb['area']} não existe na semente.");
        }
        $stHab->execute([':a' => $areaPorSigla[$hb['area']], ':c' => $hb['codigo'],
                         ':k' => $hb['competencia'] ?? null, ':d' => $hb['descricao']]);
        $habId[$hb['codigo']] = (int) $pdo->lastInsertId();
    }

    // assuntos e suas ligações
    $stAss = $pdo->prepare('INSERT INTO assuntos (area_id, slug, nome, descricao, texto, ordem) VALUES (:a, :s, :n, :d, :t, :o)');
    $stLigaH = $pdo->prepare('INSERT INTO assunto_habilidade (assunto_id, habilidade_id) VALUES (:a, :h)');
    $stLigaC = $pdo->prepare('INSERT INTO assunto_competencia_redacao (assunto_id, numero, titulo) VALUES (:a, :n, :t)');
    $assuntoId = [];
    foreach ($semente['assuntos'] as $s) {
        $stAss->execute([':a' => $areaId[$s['area']], ':s' => $s['slug'], ':n' => $s['nome'], ':d' => $s['descricao'], ':t' => $s['texto'] ?? null, ':o' => (int) $s['ordem']]);
        $id = (int) $pdo->lastInsertId();
        $assuntoId[$s['area'] . '/' . $s['slug']] = $id;
        foreach ($s['habilidades'] ?? [] as $codigo) {
            if (!isset($habId[$codigo])) {
                throw new RuntimeException("Habilidade $codigo do assunto {$s['slug']} não está na semente.");
            }
            $stLigaH->execute([':a' => $id, ':h' => $habId[$codigo]]);
        }
        foreach ($s['competencias_redacao'] ?? [] as $c) {
            $stLigaC->execute([':a' => $id, ':n' => (int) $c['numero'], ':t' => $c['titulo']]);
        }
    }

    // aulas: cada vídeo entra dentro do seu assunto, e a área da aula é a do assunto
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
        $stAula->execute([
            ':area' => $areaId[$au['area']], ':ass' => $assuntoId[$chave], ':t' => $au['titulo'], ':y' => $au['youtube_id'],
            ':i' => (int) ($au['inicio_seg'] ?? 0), ':d' => $au['duracao_min'] ?? null, ':c' => $au['canal'] ?? null,
            ':tv' => $au['titulo_video'] ?? null, ':r' => !empty($au['revisada']) ? 1 : 0, ':o' => (int) $au['ordem'],
            ':p' => !empty($au['publicada']) ? 1 : 0, ':agora' => $agora, ':agora2' => $agora,
        ]);
    }

    // metadados (de onde veio cada coisa)
    $meta = [
        'semente_gerada_em'   => (string) ($semente['gerada_em'] ?? ''),
        'videos_verificados_em' => (string) ($semente['verificado_em'] ?? ''),
    ];
    foreach (($semente['meta']['matriz'] ?? []) as $k => $v) {
        $meta['matriz_' . $k] = (string) $v;
    }
    $stMeta = $pdo->prepare('INSERT INTO metadados (chave, valor) VALUES (:c, :v)');
    foreach ($meta as $c => $v) {
        if ($v !== '') {
            $stMeta->execute([':c' => $c, ':v' => $v]);
        }
    }

    // administrador
    $email = mb_strtolower(trim((string) ($opcoes['email'] ?? 'admin@tutor.local')));
    $senha = substr(strtr(base64_encode(random_bytes(18)), '+/=', 'xyz'), 0, 16);
    $pdo->prepare('INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em) VALUES (:n, :e, :h, :p, 1, :c)')
        ->execute([':n' => 'Administrador', ':e' => $email, ':h' => password_hash($senha, PASSWORD_DEFAULT), ':p' => 'admin', ':c' => $agora]);

    $pdo->commit();
} catch (Throwable $e) {
    if ($pdo->inTransaction()) {
        $pdo->rollBack();
    }
    falhar('Falha ao carregar a semente: ' . $e->getMessage() . "\nO banco foi mantido vazio de dados. Apague o arquivo e tente de novo.");
}

// questões do Enem (opcional): se o arquivo existir, entram junto
$arquivoQuestoes = (string) ($opcoes['questoes'] ?? (getenv('TUTOR_SEM_QUESTOES') === '1' ? '' : __DIR__ . '/questoes.json'));
$resumoQuestoes = '';
if ($arquivoQuestoes !== '' && is_file($arquivoQuestoes)) {
    require_once __DIR__ . '/../app/questoes_carga.php';
    try {
        [$nh, $nq] = carregar_questoes($pdo, json_decode((string) file_get_contents($arquivoQuestoes), true) ?: []);
        $resumoQuestoes = "Questões do Enem: $nq (habilidades: $nh)\n";
    } catch (Throwable $e) {
        $resumoQuestoes = 'Questões do Enem NÃO carregadas: ' . $e->getMessage() . "\n";
    }
}

echo "Banco criado: $dsn\n";
echo 'Áreas: ' . count($semente['areas']) . ' | Assuntos: ' . count($semente['assuntos'])
   . ' | Aulas: ' . count($semente['aulas']) . ' | Habilidades: ' . count($semente['habilidades'] ?? []) . "\n" . $resumoQuestoes . "\n";
echo "Administrador criado. Anote agora (a senha não será mostrada de novo):\n";
echo "  e-mail: $email\n";
echo "  senha:  $senha\n";
