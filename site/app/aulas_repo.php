<?php
declare(strict_types=1);

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/youtube.php';

/**
 * Lê um ID inteiro positivo da URL. Só aceita dígitos (até 9): "1 OR 1=1", "abc", "-1" e "1.5" viram 0.
 * Retorna 0 quando ausente ou inválido.
 */
function parametro_id(string $chave): int
{
    $v = $_GET[$chave] ?? '';
    return (is_string($v) && ctype_digit($v) && strlen($v) <= 9) ? (int) $v : 0;
}

/* ------------------------------------------------------------------- áreas */

/** Lista de áreas: [id, slug, nome, sigla_matriz]. */
function areas_lista(): array
{
    return db()->query('SELECT id, slug, nome, sigla_matriz FROM areas ORDER BY ordem, id')->fetchAll();
}

function area_por_slug(string $slug): ?array
{
    foreach (areas_lista() as $a) {
        if ($a['slug'] === $slug) {
            return $a;
        }
    }
    return null;
}

function area_existe(int $id): bool
{
    $st = db()->prepare('SELECT 1 FROM areas WHERE id = :id');
    $st->execute([':id' => $id]);
    return (bool) $st->fetchColumn();
}

/** Números por área, só com aulas publicadas: assuntos com aula e total de aulas. */
function areas_com_contagem(): array
{
    $sql = "SELECT ar.id, ar.slug, ar.nome,
                   (SELECT COUNT(DISTINCT a.assunto_id) FROM aulas a WHERE a.area_id = ar.id AND a.publicada = 1) AS assuntos,
                   (SELECT COUNT(*) FROM aulas a WHERE a.area_id = ar.id AND a.publicada = 1) AS aulas
              FROM areas ar ORDER BY ar.ordem, ar.id";
    return db()->query($sql)->fetchAll();
}

/* ----------------------------------------------------------------- assuntos */

/** Todos os assuntos, em ordem de estudo, com a área e a contagem de aulas (publicadas e total). */
function assuntos_lista(bool $apenasComAulaPublicada = false): array
{
    $sql = "SELECT s.id, s.slug, s.nome, s.descricao, s.ordem, s.area_id, ar.slug AS area_slug, ar.nome AS area_nome,
                   (SELECT COUNT(*) FROM aulas a WHERE a.assunto_id = s.id) AS aulas_total,
                   (SELECT COUNT(*) FROM aulas a WHERE a.assunto_id = s.id AND a.publicada = 1) AS aulas_publicadas
              FROM assuntos s JOIN areas ar ON ar.id = s.area_id
          ORDER BY ar.ordem, ar.id, s.ordem, s.id";
    $linhas = db()->query($sql)->fetchAll();
    return $apenasComAulaPublicada ? array_values(array_filter($linhas, fn ($l) => (int) $l['aulas_publicadas'] > 0)) : $linhas;
}

/**
 * Texto de apoio do assunto em HTML seguro. Formato (parecido com Markdown, só o que é preciso):
 *   linha em branco separa parágrafos; `## Título` vira subtítulo; linhas `- item` viram lista; `1. item` lista numerada;
 *   `> texto` vira destaque (dica ou aviso); `**negrito**` e `*itálico*`. Todo o resto é escapado (nada de HTML do texto passa).
 */
function texto_apoio_html(?string $texto): string
{
    $texto = trim(str_replace("\r\n", "\n", (string) $texto));
    if ($texto === '') {
        return '';
    }
    $inline = static function (string $s): string {
        $s = h($s);
        $s = preg_replace('/\*\*(.+?)\*\*/u', '<strong>$1</strong>', $s) ?? $s;
        return preg_replace('/(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])/u', '<em>$1</em>', $s) ?? $s;
    };
    $html = '';
    foreach (preg_split('/\n{2,}/', $texto) ?: [] as $bloco) {
        $linhas = explode("\n", trim($bloco));
        $primeira = $linhas[0];
        if (str_starts_with($primeira, '## ')) {
            $html .= '<h3>' . $inline(substr($primeira, 3)) . "</h3>\n";
            $linhas = array_slice($linhas, 1);
            if ($linhas === []) {
                continue;
            }
            $primeira = $linhas[0];
        }
        if (preg_match('/^- /', $primeira) === 1) {
            $html .= "<ul>\n";
            foreach ($linhas as $l) {
                $html .= '<li>' . $inline(preg_replace('/^- /', '', $l) ?? $l) . "</li>\n";
            }
            $html .= "</ul>\n";
        } elseif (preg_match('/^\d+\. /', $primeira) === 1) {
            $html .= "<ol>\n";
            foreach ($linhas as $l) {
                $html .= '<li>' . $inline(preg_replace('/^\d+\. /', '', $l) ?? $l) . "</li>\n";
            }
            $html .= "</ol>\n";
        } elseif (str_starts_with($primeira, '> ')) {
            $html .= '<p class="destaque">' . $inline(implode(' ', array_map(fn ($l) => ltrim(substr($l, 1)), $linhas))) . "</p>\n";
        } else {
            $html .= '<p>' . $inline(implode(' ', $linhas)) . "</p>\n";
        }
    }
    return $html;
}

function obter_assunto(int $id): ?array
{
    $st = db()->prepare('SELECT s.*, ar.slug AS area_slug, ar.nome AS area_nome FROM assuntos s JOIN areas ar ON ar.id = s.area_id WHERE s.id = :id');
    $st->execute([':id' => $id]);
    return $st->fetch() ?: null;
}

function assunto_por_slug(string $areaSlug, string $slug): ?array
{
    $st = db()->prepare('SELECT s.*, ar.slug AS area_slug, ar.nome AS area_nome FROM assuntos s JOIN areas ar ON ar.id = s.area_id
                          WHERE ar.slug = :a AND s.slug = :s');
    $st->execute([':a' => $areaSlug, ':s' => $slug]);
    return $st->fetch() ?: null;
}

/** Habilidades da Matriz ligadas ao assunto: [codigo, competencia, descricao]. */
function habilidades_do_assunto(int $assuntoId): array
{
    $st = db()->prepare('SELECT h.codigo, h.competencia, h.descricao FROM assunto_habilidade ah JOIN habilidades h ON h.id = ah.habilidade_id
                          WHERE ah.assunto_id = :a ORDER BY h.competencia, h.id');
    $st->execute([':a' => $assuntoId]);
    return $st->fetchAll();
}

/** Competências da redação (Cartilha do Inep) ligadas ao assunto. */
function competencias_redacao_do_assunto(int $assuntoId): array
{
    $st = db()->prepare('SELECT numero, titulo FROM assunto_competencia_redacao WHERE assunto_id = :a ORDER BY numero');
    $st->execute([':a' => $assuntoId]);
    return $st->fetchAll();
}

function metadado(string $chave): ?string
{
    $st = db()->prepare('SELECT valor FROM metadados WHERE chave = :c');
    $st->execute([':c' => $chave]);
    $v = $st->fetchColumn();
    return $v === false ? null : (string) $v;
}

/** Valida e normaliza os dados do formulário de assunto. Retorna [dados, erros]. */
function validar_assunto(array $in, ?int $idAtual = null): array
{
    $erros = [];
    $d = [];
    $nome = trim((string) ($in['nome'] ?? ''));
    $d['nome'] = $nome;
    if (!mb_check_encoding($nome, 'UTF-8') || mb_strlen($nome) < 3 || mb_strlen($nome) > 160) {
        $erros['nome'] = 'Informe o nome do assunto, com 3 a 160 caracteres.';
    }
    $areaId = filter_var($in['area_id'] ?? null, FILTER_VALIDATE_INT);
    $d['area_id'] = $areaId === false ? 0 : (int) $areaId;
    if ($areaId === false || !area_existe((int) $areaId)) {
        $erros['area_id'] = 'Escolha uma das áreas da lista.';
    }
    $slug = trim((string) ($in['slug'] ?? ''));
    if ($slug === '' && !isset($erros['nome'])) {
        $slug = trim((string) preg_replace('/[^a-z0-9]+/', '-', strtolower((string) iconv('UTF-8', 'ASCII//TRANSLIT//IGNORE', $nome))), '-');
    }
    $d['slug'] = $slug;
    if ($slug === '' && isset($erros['nome'])) {
        // sem nome válido não há de onde gerar o endereço: o erro do nome já explica
    } elseif (preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/', $slug) !== 1 || strlen($slug) > 80) {
        $erros['slug'] = 'O endereço do assunto usa só letras minúsculas, números e hífen (até 80 caracteres).';
    } elseif ($d['area_id'] > 0) {
        $st = db()->prepare('SELECT id FROM assuntos WHERE area_id = :a AND slug = :s');
        $st->execute([':a' => $d['area_id'], ':s' => $slug]);
        $outro = $st->fetchColumn();
        if ($outro !== false && (int) $outro !== (int) $idAtual) {
            $erros['slug'] = 'Já existe um assunto com esse endereço nesta área.';
        }
    }
    $desc = trim((string) ($in['descricao'] ?? ''));
    $d['descricao'] = $desc === '' ? null : $desc;
    if ($desc !== '' && (!mb_check_encoding($desc, 'UTF-8') || mb_strlen($desc) > 500)) {
        $erros['descricao'] = 'A descrição pode ter até 500 caracteres.';
    }
    $texto = trim(str_replace("\r\n", "\n", (string) ($in['texto'] ?? '')));
    $d['texto'] = $texto === '' ? null : $texto;
    if ($texto !== '' && (!mb_check_encoding($texto, 'UTF-8') || mb_strlen($texto) > 9000)) {
        $erros['texto'] = 'O texto de apoio pode ter até 9000 caracteres.';
    }
    $ordemBruta = trim((string) ($in['ordem'] ?? ''));
    $ordem = $ordemBruta === '' ? 0 : filter_var($ordemBruta, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0, 'max_range' => 9999]]);
    $d['ordem'] = $ordem === false ? 0 : (int) $ordem;
    if ($ordem === false) {
        $erros['ordem'] = 'Informe a ordem como número de 0 a 9999.';
    }
    return [$d, $erros];
}

function criar_assunto(array $d): int
{
    $st = db()->prepare('INSERT INTO assuntos (area_id, slug, nome, descricao, texto, ordem) VALUES (:a, :s, :n, :d, :t, :o)');
    $st->execute([':a' => $d['area_id'], ':s' => $d['slug'], ':n' => $d['nome'], ':d' => $d['descricao'], ':t' => $d['texto'], ':o' => $d['ordem']]);
    return (int) db()->lastInsertId();
}

/** Atualiza o assunto. Se a área mudou, as aulas dele acompanham (a aula sempre fica na área do seu assunto). */
function atualizar_assunto(int $id, array $d): bool
{
    $pdo = db();
    $pdo->beginTransaction();
    $st = $pdo->prepare('UPDATE assuntos SET area_id = :a, slug = :s, nome = :n, descricao = :d, texto = :t, ordem = :o WHERE id = :id');
    $st->execute([':a' => $d['area_id'], ':s' => $d['slug'], ':n' => $d['nome'], ':d' => $d['descricao'], ':t' => $d['texto'], ':o' => $d['ordem'], ':id' => $id]);
    $pdo->prepare('UPDATE aulas SET area_id = :a WHERE assunto_id = :id')->execute([':a' => $d['area_id'], ':id' => $id]);
    $pdo->commit();
    return true;
}

/** Só exclui assunto sem aulas (as aulas teriam de ir para outro assunto antes). */
function excluir_assunto(int $id): bool
{
    $st = db()->prepare('SELECT COUNT(*) FROM aulas WHERE assunto_id = :id');
    $st->execute([':id' => $id]);
    if ((int) $st->fetchColumn() > 0) {
        return false;
    }
    $del = db()->prepare('DELETE FROM assuntos WHERE id = :id');
    $del->execute([':id' => $id]);
    return $del->rowCount() > 0;
}

/* ------------------------------------------------------------------ leitura */

/** Colunas de ordenação permitidas (nunca vêm direto da URL). Cada chave é uma lista de expressões. */
const ORDENACAO_AULAS = [
    'titulo'     => ['a.titulo'],
    'area'       => ['ar.nome'],
    'assunto'    => ['s.nome'],
    'min'        => ['COALESCE(a.duracao_min, 0)'],
    'ordem'      => ['ar.ordem', 's.ordem', 'a.ordem'],
    'atualizada' => ['a.atualizado_em'],
];

/**
 * Busca aulas com filtros, ordenação (lista permitida) e paginação.
 * $f: q (texto), area_id (int), assunto_id (int), publicada (0|1|null).
 * @return array{linhas: array, total: int, paginas: int, pagina: int}
 */
function buscar_aulas(array $f, string $ordem, string $dir, int $pagina, int $porPagina): array
{
    $onde = ['1 = 1'];
    $p = [];
    if (($f['q'] ?? '') !== '') {
        // Busca sem acento nem maiúscula: "funcao" acha "Função", "CINEMÁTICA" acha "Cinemática".
        $onde[] = '(' . sql_normalizado('a.titulo') . " LIKE :q ESCAPE '!' OR " . sql_normalizado('s.nome') . " LIKE :q2 ESCAPE '!')";
        $p[':q'] = '%' . like_escapar(normalizar_texto((string) $f['q'])) . '%';
        $p[':q2'] = $p[':q'];
    }
    if (!empty($f['area_id'])) {
        $onde[] = 'a.area_id = :area';
        $p[':area'] = (int) $f['area_id'];
    }
    if (!empty($f['assunto_id'])) {
        $onde[] = 'a.assunto_id = :assunto';
        $p[':assunto'] = (int) $f['assunto_id'];
    }
    if (isset($f['publicada']) && $f['publicada'] !== null && $f['publicada'] !== '') {
        $onde[] = 'a.publicada = :pub';
        $p[':pub'] = (int) $f['publicada'];
    }
    $where = implode(' AND ', $onde);
    $colunas = ORDENACAO_AULAS[$ordem] ?? ORDENACAO_AULAS['titulo'];
    $sentido = strtolower($dir) === 'desc' ? 'DESC' : 'ASC';
    // "ordem" combina três colunas: aplica o sentido a todas
    // Textos ordenam sem considerar acento ("Área" fica junto do "A", não no fim da lista).
    $texto = ['a.titulo', 's.nome', 'ar.nome'];
    $colunaSql = implode(', ', array_map(fn ($c) => (in_array($c, $texto, true) ? sql_normalizado($c) : $c) . ' ' . $sentido, $colunas));

    $pdo = db();
    $junta = 'FROM aulas a JOIN areas ar ON ar.id = a.area_id JOIN assuntos s ON s.id = a.assunto_id';
    $st = $pdo->prepare("SELECT COUNT(*) $junta WHERE $where");
    $st->execute($p);
    $total = (int) $st->fetchColumn();

    $paginas = max(1, (int) ceil($total / $porPagina));
    $pagina = min($paginas, max(1, $pagina));

    $sql = "SELECT a.id, a.titulo, a.youtube_id, a.duracao_min, a.publicada, a.revisada, a.ordem, a.atualizado_em,
                   a.canal, a.assunto_id, ar.nome AS area_nome, ar.slug AS area_slug, s.nome AS assunto_nome, s.slug AS assunto_slug
              $junta
             WHERE $where
          ORDER BY $colunaSql, a.id ASC
             LIMIT :lim OFFSET :off";
    $st = $pdo->prepare($sql);
    foreach ($p as $k => $v) {
        $st->bindValue($k, $v, is_int($v) ? PDO::PARAM_INT : PDO::PARAM_STR);
    }
    $st->bindValue(':lim', $porPagina, PDO::PARAM_INT);
    $st->bindValue(':off', ($pagina - 1) * $porPagina, PDO::PARAM_INT);
    $st->execute();

    return ['linhas' => $st->fetchAll(), 'total' => $total, 'paginas' => $paginas, 'pagina' => $pagina];
}

function obter_aula(int $id, bool $apenasPublicada = false): ?array
{
    $sql = 'SELECT a.*, ar.nome AS area_nome, ar.slug AS area_slug, s.nome AS assunto_nome, s.slug AS assunto_slug, s.descricao AS assunto_descricao, s.texto AS assunto_texto
              FROM aulas a JOIN areas ar ON ar.id = a.area_id JOIN assuntos s ON s.id = a.assunto_id WHERE a.id = :id';
    if ($apenasPublicada) {
        $sql .= ' AND a.publicada = 1';
    }
    $st = db()->prepare($sql);
    $st->execute([':id' => $id]);
    return $st->fetch() ?: null;
}

/**
 * Aulas de uma área em ordem de estudo (assunto, depois aula), com o assunto de cada uma.
 */
function aulas_da_area(int $areaId, bool $apenasPublicadas = true): array
{
    $sql = 'SELECT a.id, a.titulo, a.duracao_min, a.publicada, a.assunto_id, s.nome AS assunto_nome, s.slug AS assunto_slug
              FROM aulas a JOIN assuntos s ON s.id = a.assunto_id WHERE a.area_id = :a'
         . ($apenasPublicadas ? ' AND a.publicada = 1' : '') . ' ORDER BY s.ordem, s.id, a.ordem, a.id';
    $st = db()->prepare($sql);
    $st->execute([':a' => $areaId]);
    return $st->fetchAll();
}

/** Próxima aula publicada da mesma área, na ordem de estudo (termina um assunto e segue para o próximo). */
function proxima_aula(array $aula): ?array
{
    $lista = aulas_da_area((int) $aula['area_id'], true);
    foreach ($lista as $i => $a) {
        if ((int) $a['id'] === (int) $aula['id']) {
            return $lista[$i + 1] ?? null;
        }
    }
    return null;
}

function primeira_aula_publicada(): ?array
{
    $id = db()->query('SELECT a.id FROM aulas a JOIN areas ar ON ar.id = a.area_id JOIN assuntos s ON s.id = a.assunto_id
                        WHERE a.publicada = 1 ORDER BY ar.ordem, s.ordem, a.ordem, a.id LIMIT 1')->fetchColumn();
    return $id ? obter_aula((int) $id, true) : null;
}

/** A primeira aula publicada de cada área (para "por onde começar"). */
function primeira_aula_por_area(): array
{
    $out = [];
    foreach (areas_lista() as $ar) {
        $lista = aulas_da_area((int) $ar['id'], true);
        if ($lista !== []) {
            $out[] = ['area' => $ar, 'aula' => $lista[0]];
        }
    }
    return $out;
}

/* -------------------------------------------------------------- validação */

/**
 * Valida os dados do formulário. Retorna [dados limpos, erros por campo].
 * Nada vindo do usuário é confiado: tudo é recortado, convertido e conferido.
 * A área da aula NÃO vem do formulário: é sempre a área do assunto escolhido.
 */
function validar_aula(array $in): array
{
    $erros = [];
    $d = [];

    $titulo = trim((string) ($in['titulo'] ?? ''));
    $d['titulo'] = $titulo;
    if (!mb_check_encoding($titulo, 'UTF-8') || mb_strlen($titulo) < 3 || mb_strlen($titulo) > 160) {
        $erros['titulo'] = 'Informe o título da aula, com 3 a 160 caracteres.';
    }

    $assuntoId = filter_var($in['assunto_id'] ?? null, FILTER_VALIDATE_INT);
    $assunto = $assuntoId === false ? null : obter_assunto((int) $assuntoId);
    $d['assunto_id'] = $assunto === null ? 0 : (int) $assunto['id'];
    $d['area_id'] = $assunto === null ? 0 : (int) $assunto['area_id'];
    if ($assunto === null) {
        $erros['assunto_id'] = 'Escolha um dos assuntos da lista.';
    }

    $link = trim((string) ($in['link'] ?? ''));
    $d['link'] = $link;
    $yid = $link === '' ? null : youtube_id_from_url($link);
    $d['youtube_id'] = $yid ?? '';
    if ($yid === null) {
        $erros['link'] = 'Cole um link do YouTube, como https://www.youtube.com/watch?v=abc123DEF45 (ou só o código do vídeo, com 11 caracteres).';
    }

    // Início do vídeo: campo explícito; se vazio, usa o tempo do link (t=90s).
    $inicioBruto = trim((string) ($in['inicio_seg'] ?? ''));
    if ($inicioBruto === '') {
        $d['inicio_seg'] = $yid !== null ? youtube_inicio_segundos($link) : 0;
    } else {
        $inicio = filter_var($inicioBruto, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0, 'max_range' => 86400]]);
        $d['inicio_seg'] = $inicio === false ? 0 : (int) $inicio;
        if ($inicio === false) {
            $erros['inicio_seg'] = 'Informe o início em segundos, de 0 a 86400 (ou deixe em branco).';
        }
    }

    $durBruta = trim((string) ($in['duracao_min'] ?? ''));
    $d['duracao_min'] = null;
    if ($durBruta !== '') {
        $dur = filter_var($durBruta, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 600]]);
        if ($dur === false) {
            $erros['duracao_min'] = 'Informe a duração em minutos, de 1 a 600 (ou deixe em branco).';
        } else {
            $d['duracao_min'] = (int) $dur;
        }
    }

    foreach (['canal' => [200, 'O canal pode ter até 200 caracteres.'], 'titulo_video' => [300, 'O título original do vídeo pode ter até 300 caracteres.']] as $campo => [$max, $msg]) {
        $valor = trim((string) ($in[$campo] ?? ''));
        $d[$campo] = $valor === '' ? null : $valor;
        if ($valor !== '' && (!mb_check_encoding($valor, 'UTF-8') || mb_strlen($valor) > $max)) {
            $erros[$campo] = $msg;
        }
    }
    $d['revisada'] = !empty($in['revisada']) ? 1 : 0;

    $resumo = trim((string) ($in['resumo'] ?? ''));
    $d['resumo'] = $resumo === '' ? null : $resumo;
    if ($resumo !== '' && (!mb_check_encoding($resumo, 'UTF-8') || mb_strlen($resumo) > 5000)) {
        $erros['resumo'] = 'O resumo pode ter até 5000 caracteres.';
    }

    $ordemBruta = trim((string) ($in['ordem'] ?? ''));
    $ordem = $ordemBruta === '' ? 0 : filter_var($ordemBruta, FILTER_VALIDATE_INT, ['options' => ['min_range' => 0, 'max_range' => 9999]]);
    $d['ordem'] = $ordem === false ? 0 : (int) $ordem;
    if ($ordem === false) {
        $erros['ordem'] = 'Informe a ordem como número de 0 a 9999.';
    }

    $d['publicada'] = !empty($in['publicada']) ? 1 : 0;

    return [$d, $erros];
}

/* ------------------------------------------------------------------ escrita */

function criar_aula(array $d): int
{
    $agora = time();
    $st = db()->prepare(
        'INSERT INTO aulas (area_id, assunto_id, titulo, youtube_id, inicio_seg, duracao_min, resumo, canal, titulo_video, revisada,
                            ordem, publicada, criado_em, atualizado_em)
         VALUES (:area, :assunto, :titulo, :yid, :inicio, :dur, :resumo, :canal, :tv, :rev, :ordem, :pub, :c, :a)'
    );
    $st->execute([
        ':area' => $d['area_id'], ':assunto' => $d['assunto_id'], ':titulo' => $d['titulo'], ':yid' => $d['youtube_id'],
        ':inicio' => $d['inicio_seg'], ':dur' => $d['duracao_min'], ':resumo' => $d['resumo'], ':canal' => $d['canal'],
        ':tv' => $d['titulo_video'], ':rev' => $d['revisada'], ':ordem' => $d['ordem'], ':pub' => $d['publicada'],
        ':c' => $agora, ':a' => $agora,
    ]);
    return (int) db()->lastInsertId();
}

function atualizar_aula(int $id, array $d): bool
{
    $st = db()->prepare(
        'UPDATE aulas SET area_id = :area, assunto_id = :assunto, titulo = :titulo, youtube_id = :yid, inicio_seg = :inicio,
                duracao_min = :dur, resumo = :resumo, canal = :canal, titulo_video = :tv, revisada = :rev,
                ordem = :ordem, publicada = :pub, atualizado_em = :a
          WHERE id = :id'
    );
    $st->execute([
        ':area' => $d['area_id'], ':assunto' => $d['assunto_id'], ':titulo' => $d['titulo'], ':yid' => $d['youtube_id'],
        ':inicio' => $d['inicio_seg'], ':dur' => $d['duracao_min'], ':resumo' => $d['resumo'], ':canal' => $d['canal'],
        ':tv' => $d['titulo_video'], ':rev' => $d['revisada'], ':ordem' => $d['ordem'], ':pub' => $d['publicada'],
        ':a' => time(), ':id' => $id,
    ]);
    return $st->rowCount() > 0;
}

function excluir_aula(int $id): bool
{
    $st = db()->prepare('DELETE FROM aulas WHERE id = :id');
    $st->execute([':id' => $id]);
    return $st->rowCount() > 0;
}
