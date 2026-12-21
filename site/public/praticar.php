<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/**
 * Prática de questões do Enem dentro do site (D47). Tudo é renderizado no servidor (funciona sem JavaScript; as teclas A a E são um extra):
 *   GET  ?assunto=area/slug&n=5  ou  ?areas[]=MT&areas[]=CN&n=10   começa uma rodada e volta para esta página sem parâmetros;
 *   POST acao=responder           grava a resposta e mostra o gabarito;
 *   POST acao=proxima             vai para a próxima questão (ou para o resultado);
 *   POST acao=sair                encerra a rodada.
 * O gabarito só sai do banco depois que a pessoa responde.
 */
if (!questoes_internas_existem()) {
    http_response_code(404);
    abrir_app('Questões', 'questoes');
    echo '<h1>Questões</h1><div class="aviso" role="status"><p>As questões do site ainda não foram carregadas neste servidor. Quem administra o site pode carregá-las com '
       . '<code>php database/carregar-questoes.php</code>.</p></div>';
    fechar_app();
    exit;
}
iniciar_sessao(true);

if (!progresso_ativo()) {                                  // visita pública sem login: o histórico precisa de uma conta
    abrir_app('Questões', 'questoes');
    echo '<h1><span class="marca-texto">Questões do Enem</span></h1>'
       . '<div class="aviso" role="status"><p>Para praticar e guardar o seu histórico de acertos, <a href="' . h(u('entrar.php')) . '">entre na sua conta</a> '
       . 'ou <a href="' . h(u('cadastrar.php')) . '">crie uma</a> (leva um minuto; pode ser com o Google).</p></div>';
    fechar_app();
    exit;
}
$uid = usuario_progresso_id();

/* ------------------------------------------------------------- começar uma rodada */
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'GET' && (isset($_GET['assunto']) || isset($_GET['areas']) || isset($_GET['n']))) {
    $filtro = pratica_filtro($_GET);
    $n = in_array((int) ($_GET['n'] ?? 0), PRATICA_QUANTIDADES, true) ? (int) $_GET['n'] : ((($filtro['tipo'] ?? '') === 'assunto') ? 5 : 10);
    $ids = $filtro === null ? [] : pratica_escolher($uid, $filtro, $n);
    if ($ids === []) {
        flash('erro', 'Não encontrei questões para esse pedido. Escolha outra área ou outro assunto.');
        unset($_SESSION['pratica']);
        redirecionar('questoes.php');
    }
    $_SESSION['pratica'] = ['filtro' => $filtro, 'n' => $n, 'ids' => $ids, 'i' => 0, 'resp' => [], 'acertos' => 0,
                            'voltar' => caminho_do_site_valido($_GET['voltar'] ?? null), 'proxima' => caminho_do_site_valido($_GET['proxima'] ?? null)];
    redirecionar('praticar.php');
}

$rodada = $_SESSION['pratica'] ?? null;
if (!is_array($rodada) || !isset($rodada['ids'])) {
    redirecionar('questoes.php');
}

/* ------------------------------------------------------------- ações */
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
    csrf_exigir();
    $acao = (string) ($_POST['acao'] ?? '');
    $atual = $rodada['ids'][$rodada['i']] ?? null;
    if ($acao === 'sair') {
        unset($_SESSION['pratica']);
        redirecionar('questoes.php');
    }
    if ($acao === 'responder' && $atual !== null && !isset($rodada['resp'][$atual]) && (int) ($_POST['questao'] ?? 0) === $atual) {
        $r = pratica_registrar($uid, $atual, (string) ($_POST['marcada'] ?? ''));
        if ($r !== null) {
            $_SESSION['pratica']['resp'][$atual] = ['marcada' => (string) $_POST['marcada'], 'acertou' => $r['acertou'], 'gabarito' => $r['gabarito']];
            $_SESSION['pratica']['acertos'] += $r['acertou'] ? 1 : 0;
        }
    } elseif ($acao === 'proxima' && $atual !== null && isset($rodada['resp'][$atual])) {
        $_SESSION['pratica']['i'] = $rodada['i'] + 1;
    }
    redirecionar('praticar.php');
}

/* ------------------------------------------------------------- mostrar */
$n = count($rodada['ids']);
$i = (int) $rodada['i'];
$titulo = (string) $rodada['filtro']['titulo'];
$voltar = $rodada['voltar'];
$proxima = $rodada['proxima'];
abrir_app('Praticando: ' . $titulo, 'questoes');
echo flash_html();
$feitas = min($i + (isset($rodada['resp'][$rodada['ids'][$i] ?? 0]) ? 1 : 0), $n);
$nomeArea = fn (string $a): string => PRATICA_AREAS[$a] ?? $a;
?>
<h1><span class="marca-texto">Praticando: <?= h($titulo) ?></span></h1>
<div class="pratica__topo">
  <p class="meta"><?= $feitas ?> de <?= $n ?> questões respondidas</p>
  <progress value="<?= $feitas ?>" max="<?= $n ?>" aria-label="Progresso da prática"><?= $feitas ?> de <?= $n ?></progress>
  <form method="post" action="<?= h(u('praticar.php')) ?>"><?= csrf_campo() ?><input type="hidden" name="acao" value="sair"><button class="btn btn--sutil" type="submit">Sair da prática</button></form>
</div>

<?php if ($i >= $n): ?>
  <?php $acertos = (int) $rodada['acertos'];
        $pct = (int) round(100 * $acertos / $n);
        $conselho = $pct >= 80 ? 'Muito bem! Você pode seguir para o próximo assunto.' : ($pct >= 50 ? 'Bom caminho. Reveja na aula o que errou e tente mais algumas.' : 'Vale rever a aula e o texto de apoio, e depois tentar de novo.');
        $maisLink = u('praticar.php') . '?' . http_build_query(array_filter([
            'assunto' => $rodada['filtro']['assunto'], 'areas' => $rodada['filtro']['tipo'] === 'areas' ? $rodada['filtro']['areas'] : null,
            'n' => $n, 'voltar' => $voltar, 'proxima' => $proxima]), '', '&', PHP_QUERY_RFC3986); ?>
  <section class="bloco" aria-labelledby="t-res">
    <h2 id="t-res">Prática concluída</h2>
    <p class="lead">Você acertou <strong><?= $acertos ?> de <?= $n ?></strong> (<?= $pct ?>%) em <?= h($titulo) ?>.</p>
    <p><?= h($conselho) ?></p>
    <div class="aula__fixar-acoes">
      <?php if ($voltar !== null): ?><a class="btn" href="<?= h($voltar) ?>">Voltar à aula</a><?php endif; ?>
      <?php if ($proxima !== null): ?><a class="btn btn--secundario" href="<?= h($proxima) ?>">Ir para a próxima aula</a><?php endif; ?>
      <a class="btn btn--secundario" href="<?= h($maisLink) ?>">Mais <?= $n ?> questões</a>
      <a class="btn btn--secundario" href="<?= h(u('questoes.php')) ?>">Escolher outras áreas ou assuntos</a>
    </div>
    <p class="meta">As respostas ficam no seu histórico em <a href="<?= h(u('questoes.php')) ?>">Questões</a>.</p>
  </section>
<?php else:
    $id = (int) $rodada['ids'][$i];
    $resp = $rodada['resp'][$id] ?? null;
    $q = pratica_questao($id, false);
    if ($q === null): ?>
      <div class="aviso aviso--atencao"><p>Esta questão não está mais disponível. <a href="<?= h(u('questoes.php')) ?>">Escolher outra prática</a>.</p></div>
    <?php else: ?>
  <article class="pratica__questao" aria-labelledby="t-q">
    <h2 id="t-q">Questão <?= $i + 1 ?> de <?= $n ?></h2>
    <p class="meta">Enem <?= (int) $q['ano'] ?>, questão <?= (int) $q['numero'] ?> · <?= h($nomeArea((string) $q['area'])) ?></p>
    <img class="pratica__imagem" src="<?= h(u('assets/questoes/' . $q['imagem'])) ?>" alt="Enunciado e alternativas da questão <?= (int) $q['numero'] ?> do Enem <?= (int) $q['ano'] ?>" loading="eager">
    <?php if ($resp === null): ?>
      <form method="post" action="<?= h(u('praticar.php')) ?>" class="pratica__alternativas" aria-label="Escolha a alternativa">
        <?= csrf_campo() ?><input type="hidden" name="acao" value="responder"><input type="hidden" name="questao" value="<?= $id ?>">
        <?php foreach (['A', 'B', 'C', 'D', 'E'] as $L): ?>
          <button type="submit" name="marcada" value="<?= $L ?>" class="pratica__alt" data-letra="<?= $L ?>" aria-label="Alternativa <?= $L ?>"><?= $L ?></button>
        <?php endforeach; ?>
      </form>
      <p class="meta">Atalho: as teclas <kbd>A</kbd> a <kbd>E</kbd>.</p>
    <?php else: ?>
      <div class="pratica__alternativas" role="group" aria-label="Alternativas">
        <?php foreach (['A', 'B', 'C', 'D', 'E'] as $L):
            $cls = $L === $resp['gabarito'] ? ' pratica__alt--certa' : ($L === $resp['marcada'] ? ' pratica__alt--errada' : ''); ?>
          <span class="pratica__alt<?= $cls ?>" aria-label="Alternativa <?= $L ?><?= $L === $resp['gabarito'] ? ', gabarito' : '' ?><?= $L === $resp['marcada'] ? ', a sua resposta' : '' ?>"><?= $L ?></span>
        <?php endforeach; ?>
      </div>
      <div class="aviso <?= $resp['acertou'] ? 'aviso--sucesso' : 'aviso--atencao' ?>" role="status">
        <p><strong><?= $resp['acertou'] ? 'Correto!' : 'Você marcou ' . h($resp['marcada']) . '.' ?></strong> O gabarito é <strong><?= h($resp['gabarito']) ?></strong>.</p>
      </div>
      <?php $fb = pratica_feedback($id);
      if ($fb !== null): ?>
      <section class="pratica__feedback" aria-labelledby="t-fb">
        <?php if ($fb['erraram'] !== null): ?>
        <h3 id="t-fb">Como foi para quem fez a prova</h3>
        <p><label for="barra-erro"><strong><?= $fb['erraram'] ?>%</strong> dos candidatos erraram esta questão.</label></p>
        <progress id="barra-erro" class="pratica__barra pratica__barra--erro" max="100" value="<?= $fb['erraram'] ?>"><?= $fb['erraram'] ?>%</progress>
        <?php if ($fb['distribuicao'] !== []): ?>
        <ul class="pratica__dist" aria-label="Percentual de candidatos que marcou cada alternativa">
          <?php foreach ($fb['distribuicao'] as $L => $v): ?>
            <li class="<?= $L === $resp['gabarito'] ? 'pratica__dist--certa' : ($L === $resp['marcada'] ? 'pratica__dist--errada' : '') ?>">
              <span class="pratica__dist-letra"><?= h($L) ?></span>
              <progress class="pratica__barra" max="100" value="<?= h((string) $v) ?>"><?= h((string) $v) ?>%</progress>
              <span class="pratica__dist-pct"><?= h(number_format($v, 1, ',', '')) ?>%</span>
            </li>
          <?php endforeach; ?>
        </ul>
        <?php endif; ?>
        <?php if (!$resp['acertou'] && isset($fb['distribuicao'][$resp['marcada']])): ?>
          <p class="meta"><?= h(number_format($fb['distribuicao'][$resp['marcada']], 1, ',', '')) ?>% dos candidatos também marcaram a alternativa <?= h($resp['marcada']) ?>.</p>
        <?php endif; ?>
        <?php else: ?>
        <h3 id="t-fb">Explicação</h3>
        <?php endif; ?>
        <?php if ($fb['explicacao'] !== null || ($fb['explicacoes_erradas'][$resp['marcada']] ?? null) !== null): ?>
          <h3>Por que a resposta correta é a <?= h($resp['gabarito']) ?></h3>
          <?php if ($fb['explicacao'] !== null): ?><p><?= nl2br(h($fb['explicacao'])) ?></p><?php endif; ?>
          <?php if (!$resp['acertou'] && isset($fb['explicacoes_erradas'][$resp['marcada']])): ?>
            <p><strong>Sobre a alternativa <?= h($resp['marcada']) ?>:</strong> <?= nl2br(h($fb['explicacoes_erradas'][$resp['marcada']])) ?></p>
          <?php endif; ?>
          <?php if ($fb['rotulo'] !== null): ?><p class="meta"><?= h($fb['rotulo']) ?></p><?php endif; ?>
        <?php endif; ?>
        <?php if ($fb['erraram'] !== null): ?><p class="meta">Percentuais calculados com os participantes da prova do Enem (microdados do Inep).</p><?php endif; ?>
      </section>
      <?php endif; ?>
      <p class="meta">Habilidade avaliada: <?= h((string) $q['habilidade']) ?>. <?= h((string) $q['habilidade_descricao']) ?></p>
      <p class="meta">Fonte: prova do Enem <?= (int) $q['ano'] ?> (Inep)<?php if (!empty($q['link_prova'])): ?>. <a href="<?= h($q['link_prova']) ?>" rel="noopener noreferrer" target="_blank">Abrir a prova original no site do Inep</a><?php endif; ?>.</p>
      <form method="post" action="<?= h(u('praticar.php')) ?>"><?= csrf_campo() ?><input type="hidden" name="acao" value="proxima">
        <button type="submit" class="btn" id="proxima-questao" autofocus><?= $i + 1 >= $n ? 'Ver o resultado' : 'Próxima questão' ?></button></form>
    <?php endif; ?>
  </article>
    <?php endif; ?>
<?php endif;
fechar_app();
