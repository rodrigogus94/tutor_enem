<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

abrir_publico('Aulas em vídeo organizadas por assunto');
$amostra = primeira_aula_publicada();
$linkAmostra = h($amostra !== null ? u('aula.php?id=' . (int) $amostra['id']) : u('biblioteca.php'));
$areas = areas_com_contagem();
$totalAulas = array_sum(array_map(fn ($a) => (int) $a['aulas'], $areas));
$totalAssuntos = array_sum(array_map(fn ($a) => (int) $a['assuntos'], $areas));
$comecar = primeira_aula_por_area();
$matematica = array_values(array_filter(assuntos_lista(true), fn ($s) => $s['area_slug'] === 'matematica'));
?>
<section class="secao heroi-secao">
  <div class="container heroi">
    <div class="heroi__texto">
      <h1>Estude para o Enem com <span class="marca-texto">videoaulas por assunto</span>.</h1>
      <p class="heroi__apoio"><?= (int) $totalAulas ?> videoaulas em <?= (int) $totalAssuntos ?> assuntos, nas cinco áreas do Enem. Cada vídeo fica no assunto a que pertence.</p>
      <?php $logado = usuario_atual(); if ($logado !== null): ?>
        <p class="aviso aviso--sucesso" role="status" id="boas-vindas">Você entrou como <strong><?= h((string) $logado['nome']) ?></strong>. O seu progresso e o seu cronograma ficam na sua conta.</p>
      <?php endif; ?>
      <p class="heroi__acoes">
        <a class="btn btn--grande" href="<?= h(u('painel.php')) ?>"><?= $logado !== null ? 'Continuar no painel' : 'Abrir o painel' ?></a>
        <a class="btn btn--secundario btn--grande" href="<?= $linkAmostra ?>">Ver uma aula</a>
      </p>
    </div>

    <?php if ($matematica !== []): ?>
    <figure class="folha" aria-label="Assuntos de Matemática">
      <figcaption class="folha__titulo">Matemática por assunto</figcaption>
      <ul class="folha__lista">
        <?php foreach (array_slice($matematica, 0, 6) as $i => $s): ?>
          <li><span class="folha__dia"><?= $i + 1 ?></span>
              <span><a href="<?= h(u('biblioteca.php?assunto=' . (int) $s['id'])) ?>"><?= h($s['nome']) ?></a> <span class="meta">· <?= (int) $s['aulas_publicadas'] ?> aulas</span></span></li>
        <?php endforeach; ?>
      </ul>
    </figure>
    <?php endif; ?>
  </div>
</section>

<section class="secao secao--clara" id="areas" aria-labelledby="t-areas">
  <div class="container">
    <h2 id="t-areas">As cinco áreas do Enem em um só lugar</h2>
    <div class="areas">
      <?php foreach ($areas as $a): ?>
        <article class="cartao area <?= $a['slug'] === 'redacao' ? 'area--escura' : '' ?>">
          <h3><a href="<?= h(u('biblioteca.php?area=' . rawurlencode($a['slug']))) ?>"><?= h($a['nome']) ?></a></h3>
          <p><?= (int) $a['assuntos'] ?> <?= (int) $a['assuntos'] === 1 ? 'assunto' : 'assuntos' ?> · <?= (int) $a['aulas'] ?> <?= (int) $a['aulas'] === 1 ? 'aula' : 'aulas' ?></p>
        </article>
      <?php endforeach; ?>
    </div>
  </div>
</section>

<section class="secao" id="como-funciona" aria-labelledby="t-como">
  <div class="container">
    <h2 id="t-como">Como funciona</h2>
    <ol class="passos">
      <li><h3>Escolha a área e o assunto</h3><p>Em cada área, as aulas ficam agrupadas por assunto, em ordem de estudo.</p></li>
      <li><h3>Assista e marque</h3><p>O vídeo toca aqui mesmo. Ao terminar, marque a aula como concluída.</p></li>
      <li><h3>Pratique e acompanhe</h3><p>O painel mostra o que falta e, se o app de questões estiver em uso, o plano e os provões dele.</p></li>
    </ol>
  </div>
</section>

<?php if ($comecar !== []): ?>
<section class="secao secao--clara" id="comecar" aria-labelledby="t-comecar">
  <div class="container">
    <h2 id="t-comecar">Por onde começar</h2>
    <ul class="comecar">
      <?php foreach ($comecar as $c): ?>
        <li class="cartao">
          <span class="meta"><?= h($c['area']['nome']) ?> · <?= h($c['aula']['assunto_nome']) ?></span>
          <a href="<?= h(u('aula.php?id=' . (int) $c['aula']['id'])) ?>"><?= h($c['aula']['titulo']) ?></a>
        </li>
      <?php endforeach; ?>
    </ul>
  </div>
</section>
<?php endif; ?>

<section class="secao" id="amostra" aria-labelledby="t-amostra">
  <div class="container amostra">
    <div>
      <h2 id="t-amostra">Experimente uma aula</h2>
      <p>O vídeo vem do YouTube e toca dentro da página. Se preferir, abra direto no YouTube.</p>
      <p><a class="btn btn--secundario" href="<?= $linkAmostra ?>">Abrir a aula completa</a></p>
    </div>
    <div>
      <?= $amostra !== null
          ? youtube_cartao_leve_html($amostra['youtube_id'], $amostra['titulo'], (int) $amostra['inicio_seg'])
          : '<p class="aviso">Nenhuma aula publicada ainda.</p>' ?>
    </div>
  </div>
</section>

<section class="secao secao--clara" id="duvidas" aria-labelledby="t-duvidas">
  <div class="container">
    <h2 id="t-duvidas">Dúvidas frequentes</h2>
    <div class="leitura">
      <details class="faq"><summary>Os vídeos foram revisados por um professor?</summary><p>Não por um professor. Cada vídeo foi escolhido por busca, e o autor do projeto assistiu a todos e confirmou que tratam do assunto em que estão. Mesmo assim, confira o conteúdo com o seu professor ou material. Cada aula mostra o canal de origem.</details>
      <details class="faq"><summary>Preciso baixar algum vídeo?</summary><p>Não. Os vídeos tocam pelo player do YouTube dentro do site, e você pode abrir o vídeo no YouTube quando quiser.</p></details>
      <details class="faq"><summary>Funciona no celular?</summary><p>Sim. As páginas foram pensadas primeiro para a tela do celular.</p></details>
      <details class="faq"><summary>Meus dados ficam seguros?</summary><p>Coletamos o mínimo e não usamos rastreadores de terceiros. O player usa o modo de privacidade aprimorada do YouTube.</p></details>
    </div>
  </div>
</section>

<section class="chamada-final">
  <div class="container chamada-final__in">
    <h2>Comece pela primeira aula</h2>
    <a class="btn btn--claro btn--grande" href="<?= $linkAmostra ?>">Ver a primeira aula</a>
  </div>
</section>
<?php fechar_publico();
