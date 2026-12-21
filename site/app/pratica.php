<?php
declare(strict_types=1);

/**
 * Prática de questões do Enem DENTRO do site (D47): as questões (imagens + gabarito) ficam no banco e na pasta do próprio site, então funciona na
 * hospedagem e no link público, sem o computador do autor ligado. O app de questões em Python (adaptativo, de uma pessoa só) continua existindo
 * no uso local; `questoes_modo()` escolhe qual dos dois atende.
 *
 * Aqui não há nível estimado: a escolha é simples (questões que a pessoa ainda não fez, de forma alternada entre áreas ou habilidades; depois as que
 * errou; depois as mais antigas). Cada resposta fica na conta de quem respondeu (ou no aluno local, no uso de uma pessoa só).
 */

const PRATICA_QUANTIDADES = [5, 10, 20];
const PRATICA_AREAS = ['MT' => 'Matemática', 'CN' => 'Ciências da Natureza', 'CH' => 'Ciências Humanas', 'LC' => 'Linguagens'];

/** Há questões no banco do site? (o arquivo database/questoes.json foi carregado) */
function questoes_internas_existem(): bool
{
    static $r = null;
    if ($r === null) {
        try {
            $r = db()->query('SELECT 1 FROM questoes LIMIT 1')->fetchColumn() !== false;
        } catch (Throwable $e) {
            $r = false;
        }
    }
    return $r;
}

/**
 * Qual prática atende: 'app' (o app de questões local, adaptativo), 'interno' (as questões do próprio site) ou null (nenhuma).
 * Padrão `auto`: o app local, se estiver ligado; senão as do site. Para testar as do site no próprio computador: TUTOR_QUESTOES=interno.
 */
function questoes_modo(): ?string
{
    $pref = (string) config('questoes_modo', 'auto');
    $app = questoes_disponiveis();
    $site = questoes_internas_existem();
    return match ($pref) {
        'nenhum' => null,
        'app' => $app ? 'app' : null,
        'interno' => $site ? 'interno' : null,
        default => $app ? 'app' : ($site ? 'interno' : null),
    };
}

/** Aceita só um CAMINHO de página deste site ("/aula.php?id=3"): nada de endereço completo, "//", barra invertida ou espaço. */
function caminho_do_site_valido(mixed $p): ?string
{
    if (!is_string($p) || $p === '' || strlen($p) > 300) {
        return null;
    }
    return preg_match('#^/(?!/)[^\\\\\s]*$#', $p) === 1 ? $p : null;
}

/** Questões por sigla de área, do banco do site. */
function questoes_do_site_por_area(): array
{
    $out = [];
    try {
        foreach (db()->query('SELECT area, COUNT(*) AS n FROM questoes GROUP BY area')->fetchAll() as $r) {
            $out[(string) $r['area']] = (int) $r['n'];
        }
    } catch (Throwable $e) {
    }
    return $out;
}

/** Quantas questões do site existem para estas habilidades ("MT-H3"...). */
function questoes_do_site_das_habilidades(array $chaves): int
{
    $chaves = array_values(array_filter($chaves, 'is_string'));
    if ($chaves === []) {
        return 0;
    }
    try {
        $st = db()->prepare('SELECT COUNT(*) FROM questoes WHERE habilidade IN (' . implode(',', array_fill(0, count($chaves), '?')) . ')');
        $st->execute($chaves);
        return (int) $st->fetchColumn();
    } catch (Throwable $e) {
        return 0;
    }
}

/**
 * Endereço para "responder N questões sobre este assunto", conforme o modo. Devolve null se não houver questões para o assunto.
 * `voltar` e `proxima` são caminhos do site (a prática traz a pessoa de volta).
 */
function link_pratica_assunto(string $areaSlug, string $assuntoSlug, int $assuntoId, string $assuntoNome, ?string $voltar, ?string $proxima, int $n = 5): ?string
{
    $modo = questoes_modo();
    $chaves = chaves_do_assunto($areaSlug, $assuntoSlug, $assuntoId);
    if ($modo === null || $chaves === []) {
        return null;
    }
    if ($modo === 'app') {
        return questoes_das_habilidades($chaves) === 0 ? null : questoes_url(['habilidades' => $chaves, 'n' => $n, 'titulo' => $assuntoNome, 'voltar' => $voltar, 'proxima' => $proxima]);
    }
    if (questoes_do_site_das_habilidades($chaves) === 0) {
        return null;
    }
    $q = ['assunto' => $areaSlug . '/' . $assuntoSlug, 'n' => $n];
    if (caminho_do_site_valido($voltar) !== null) {
        $q['voltar'] = $voltar;
    }
    if (caminho_do_site_valido($proxima) !== null) {
        $q['proxima'] = $proxima;
    }
    return u('praticar.php') . '?' . http_build_query($q, '', '&', PHP_QUERY_RFC3986);
}

/**
 * Entende o pedido de prática (GET): `assunto=area/slug` ou `areas[]=MT&areas[]=CN`, mais `n`. Devolve o filtro validado ou null.
 * @return array{tipo:string, titulo:string, areas:list<string>, chaves:list<string>, assunto:?string}|null
 */
function pratica_filtro(array $entrada): ?array
{
    if (array_key_exists('assunto', $entrada)) {
        $assunto = $entrada['assunto'];
        if (!is_string($assunto) || !preg_match('#^([a-z]+)/([a-z0-9-]+)$#', $assunto, $m)) {
            return null;                          // pediu um assunto e o pedido não é válido: nunca cai em "todas as áreas"
        }
        $a = assunto_por_slug($m[1], $m[2]);
        if ($a === null) {
            return null;
        }
        $chaves = chaves_do_assunto($m[1], $m[2], (int) $a['id']);
        return $chaves === [] ? null : ['tipo' => 'assunto', 'titulo' => (string) $a['nome'], 'areas' => [], 'chaves' => $chaves, 'assunto' => $assunto];
    }
    $areas = [];
    $pedidas = array_filter((array) ($entrada['areas'] ?? []), fn ($v) => is_string($v) && trim($v) !== '');
    foreach ($pedidas as $v) {
        foreach (explode(',', (string) $v) as $sigla) {
            if (isset(PRATICA_AREAS[$sigla]) && !in_array($sigla, $areas, true)) {
                $areas[] = $sigla;
            }
        }
    }
    if ($areas === []) {
        if ($pedidas !== []) {
            return null;                          // só áreas que não existem
        }
        $areas = array_keys(PRATICA_AREAS);      // nenhuma marcada: vale todas
    }
    $nomes = array_map(fn ($a) => PRATICA_AREAS[$a], $areas);
    return ['tipo' => 'areas', 'titulo' => count($areas) === count(PRATICA_AREAS) ? 'Todas as áreas' : implode(', ', $nomes),
            'areas' => $areas, 'chaves' => [], 'assunto' => null];
}

/** Respostas anteriores desta pessoa: id da questão => [tentativas, acertou na última, quando foi a última]. */
function pratica_historico(int $uid): array
{
    $st = db()->prepare('SELECT questao_id, acertou, criado_em FROM respostas_questoes WHERE usuario_id = :u ORDER BY id');
    $st->execute([':u' => $uid]);
    $h = [];
    foreach ($st->fetchAll() as $r) {
        $q = (int) $r['questao_id'];
        $h[$q] = ['tent' => ($h[$q]['tent'] ?? 0) + 1, 'acertou' => (int) $r['acertou'], 'quando' => (int) $r['criado_em']];
    }
    return $h;
}

/**
 * Escolhe `$n` questões para a pessoa: primeiro as que ela nunca fez (alternando entre áreas ou habilidades, em ordem sorteada),
 * depois as que errou da última vez (a mais antiga primeiro) e, por fim, as que acertou (a mais antiga primeiro).
 * @return list<int>
 */
function pratica_escolher(int $uid, array $filtro, int $n): array
{
    if ($filtro['tipo'] === 'assunto') {
        $marca = implode(',', array_fill(0, count($filtro['chaves']), '?'));
        $st = db()->prepare("SELECT id, habilidade AS grupo FROM questoes WHERE habilidade IN ($marca)");
        $st->execute($filtro['chaves']);
    } else {
        $marca = implode(',', array_fill(0, count($filtro['areas']), '?'));
        $st = db()->prepare("SELECT id, area AS grupo FROM questoes WHERE area IN ($marca)");
        $st->execute($filtro['areas']);
    }
    $todas = $st->fetchAll();
    $hist = pratica_historico($uid);
    $novas = [];
    $vistas = [];
    foreach ($todas as $q) {
        $id = (int) $q['id'];
        if (!isset($hist[$id])) {
            $novas[(string) $q['grupo']][] = $id;
        } else {
            $vistas[] = $id;
        }
    }
    $grupos = array_values($novas);
    shuffle($grupos);
    foreach ($grupos as &$g) {
        shuffle($g);
    }
    unset($g);
    $escolhidas = [];
    while (count($escolhidas) < $n && $grupos !== []) {         // um de cada grupo por volta
        foreach ($grupos as $i => &$g) {
            $escolhidas[] = array_pop($g);
            if ($g === []) {
                unset($grupos[$i]);
            }
            if (count($escolhidas) >= $n) {
                break;
            }
        }
        unset($g);
    }
    if (count($escolhidas) < $n) {
        usort($vistas, fn ($a, $b) => [$hist[$a]['acertou'], $hist[$a]['quando'], $a] <=> [$hist[$b]['acertou'], $hist[$b]['quando'], $b]);
        $escolhidas = array_merge($escolhidas, array_slice($vistas, 0, $n - count($escolhidas)));
    }
    return array_values(array_unique($escolhidas));
}

/** Uma questão com o que a tela precisa (o gabarito só é lido quando a pessoa responde). */
function pratica_questao(int $id, bool $comGabarito = false): ?array
{
    $st = db()->prepare('SELECT q.id, q.area, q.ano, q.numero, q.imagem, q.link_prova, q.habilidade, q.gabarito, h.descricao AS habilidade_descricao
                           FROM questoes q JOIN matriz_habilidades h ON h.chave = q.habilidade WHERE q.id = :i');
    $st->execute([':i' => $id]);
    $q = $st->fetch();
    if (!$q) {
        return null;
    }
    if (!$comGabarito) {
        unset($q['gabarito']);
    }
    return $q;
}

/**
 * O que só aparece DEPOIS de responder: quantos candidatos do Enem erraram a questão e como se distribuíram pelas alternativas (dados do Inep),
 * mais a explicação do erro, quando existir. Vem da tabela `questoes_feedback` (carregada por database/carregar-feedback.php); sem a tabela
 * ou sem a linha da questão devolve null e a tela segue como antes. Revela o gabarito de forma indireta, por isso nunca vai na tela da pergunta.
 * @return array{erraram:?int, distribuicao:array<string,float>, explicacao:?string, rotulo:?string, explicacoes_erradas:array<string,string>}|null
 */
function pratica_feedback(int $id): ?array
{
    try {
        $st = db()->prepare('SELECT taxa_acerto, distribuicao, explicacao, rotulo, explicacoes_erradas FROM questoes_feedback WHERE questao_id = :i');
        $st->execute([':i' => $id]);
        $r = $st->fetch();
    } catch (Throwable $e) {
        return null;
    }
    if (!$r) {
        return null;
    }
    $dist = [];
    foreach ((array) json_decode((string) $r['distribuicao'], true) as $letra => $v) {
        if (in_array($letra, ['A', 'B', 'C', 'D', 'E'], true) && is_numeric($v)) {
            $dist[$letra] = (float) $v;
        }
    }
    $erradas = [];
    foreach ((array) json_decode((string) $r['explicacoes_erradas'], true) as $letra => $t) {
        if (in_array($letra, ['A', 'B', 'C', 'D', 'E'], true) && is_string($t) && trim($t) !== '') {
            $erradas[$letra] = $t;
        }
    }
    $expl = is_string($r['explicacao']) && trim($r['explicacao']) !== '' ? $r['explicacao'] : null;
    $rot = is_string($r['rotulo']) && trim($r['rotulo']) !== '' ? $r['rotulo'] : null;
    $erraram = $r['taxa_acerto'] === null ? null : (int) round((1 - min(1.0, max(0.0, (float) $r['taxa_acerto']))) * 100);
    if ($erraram === null && $expl === null) {
        return null;                              // a linha existe, mas sem nada para mostrar
    }
    return ['erraram' => $erraram, 'distribuicao' => $dist,
            'explicacao' => $expl, 'rotulo' => $rot, 'explicacoes_erradas' => $erradas];
}

/** Grava a resposta e devolve [acertou, gabarito]. null se a questão não existir ou a alternativa for inválida. */
function pratica_registrar(int $uid, int $questaoId, string $marcada): ?array
{
    if (!in_array($marcada, ['A', 'B', 'C', 'D', 'E'], true)) {
        return null;
    }
    $q = pratica_questao($questaoId, true);
    if ($q === null) {
        return null;
    }
    $acertou = $marcada === $q['gabarito'] ? 1 : 0;
    db()->prepare('INSERT INTO respostas_questoes (usuario_id, questao_id, marcada, acertou, criado_em) VALUES (:u, :q, :m, :a, :t)')
        ->execute([':u' => $uid, ':q' => $questaoId, ':m' => $marcada, ':a' => $acertou, ':t' => time()]);
    return ['acertou' => $acertou === 1, 'gabarito' => (string) $q['gabarito'], 'questao' => $q];
}

/** Resumo do que a pessoa já respondeu: total, acertos e por área. */
function questoes_historico_resumo(int $uid): array
{
    $st = db()->prepare('SELECT q.area AS area, COUNT(*) AS n, SUM(r.acertou) AS ok FROM respostas_questoes r JOIN questoes q ON q.id = r.questao_id
                          WHERE r.usuario_id = :u GROUP BY q.area');
    $st->execute([':u' => $uid]);
    $res = ['total' => 0, 'acertos' => 0, 'areas' => []];
    foreach ($st->fetchAll() as $r) {
        $res['total'] += (int) $r['n'];
        $res['acertos'] += (int) $r['ok'];
        $res['areas'][(string) $r['area']] = ['n' => (int) $r['n'], 'ok' => (int) $r['ok']];
    }
    return $res;
}
