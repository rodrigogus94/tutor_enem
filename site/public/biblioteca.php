<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

$areasLista = areas_lista();
$assuntos = assuntos_lista(true);                       // só assuntos que têm aula publicada
$q = trim((string) ($_GET['q'] ?? ''));
if (mb_strlen($q) > 100) {
    $q = mb_substr($q, 0, 100);
}
$areaSlug = (string) ($_GET['area'] ?? '');
$areaSel = $areaSlug !== '' ? area_por_slug($areaSlug) : null;
$avisos = [];
if ($areaSlug !== '' && $areaSel === null) {
    $avisos[] = 'A área pedida não existe, então o filtro de área foi ignorado.';
}
if ($areaSel === null) {
    $areaSlug = '';
}
$assuntoSel = null;
$assuntoId = parametro_id('assunto');
foreach ($assuntos as $s) {
    if ((int) $s['id'] === $assuntoId) {
        $assuntoSel = $s;
    }
}
if ($assuntoSel === null) {
    if (isset($_GET['assunto']) && $_GET['assunto'] !== '') {
        $avisos[] = 'O assunto pedido não existe ou ainda não tem aulas publicadas, então o filtro de assunto foi ignorado.';
    }
    $assuntoId = 0;
}

$colunas = ['titulo', 'assunto', 'area', 'min', 'ordem'];   // lista permitida: nunca direto da URL
$ordem = in_array($_GET['ordem'] ?? '', $colunas, true) ? (string) $_GET['ordem'] : 'ordem';
$dir = (($_GET['dir'] ?? 'asc') === 'desc') ? 'desc' : 'asc';

$r = buscar_aulas(
    ['q' => $q, 'area_id' => $areaSel['id'] ?? 0, 'assunto_id' => $assuntoId, 'publicada' => 1],   // só aulas publicadas
    $ordem, $dir, (int) ($_GET['pagina'] ?? 1), 10
);
$total = $r['total'];
$pagina = $r['pagina'];
$paginas = $r['paginas'];
$status = status_das_aulas();

function link_pagina(int $p): string
{
    $params = $_GET;
    $params['pagina'] = $p;
    return u('biblioteca.php') . '?' . http_build_query($params);
}
function link_ordem(string $col): string
{
    $params = $_GET;
    $atual = $params['ordem'] ?? 'ordem';
    $params['dir'] = ($atual === $col && ($params['dir'] ?? 'asc') === 'asc') ? 'desc' : 'asc';
    $params['ordem'] = $col;
    unset($params['pagina']);
    return u('biblioteca.php') . '?' . http_build_query($params);
}
function aria_ordem(string $col, string $ordem, string $dir): string
{
    return $col === $ordem ? ' aria-sort="' . ($dir === 'asc' ? 'ascending' : 'descending') . '"' : '';
}

abrir_app('Biblioteca de aulas', 'biblioteca');
?>
<div class="cabecalho-pagina">
  <h1>Biblioteca de aulas</h1>
  <?php if ($assuntoSel !== null): ?>
    <p class="subtitulo"><?= h($assuntoSel['area_nome']) ?> · <?= h($assuntoSel['nome']) ?></p>
    <?php if (!empty($assuntoSel['descricao'])): ?><p class="meta"><?= h($assuntoSel['descricao']) ?></p><?php endif; ?>
  <?php endif; ?>
</div>

<?php foreach ($avisos as $a): ?>
  <div class="aviso aviso--atencao" role="status"><p><?= h($a) ?></p></div>
<?php endforeach; ?>

<form method="get" class="filtros" aria-label="Filtrar aulas">
  <div class="campo">
    <label for="q">Buscar por aula ou assunto</label>
    <input id="q" name="q" type="search" value="<?= h($q) ?>" placeholder="Ex.: função, juros, redação" maxlength="100">
  </div>
  <div class="campo">
    <label for="area">Área</label>
    <select id="area" name="area">
      <option value="">Todas</option>
      <?php foreach ($areasLista as $a): ?>
        <option value="<?= h($a['slug']) ?>" <?= $areaSlug === $a['slug'] ? 'selected' : '' ?>><?= h($a['nome']) ?></option>
      <?php endforeach; ?>
    </select>
  </div>
  <div class="campo">
    <label for="assunto">Assunto</label>
    <select id="assunto" name="assunto">
      <option value="">Todos</option>
      <?php
      $grupo = null;
      foreach ($assuntos as $s):
          if ($grupo !== $s['area_slug']) {
              if ($grupo !== null) { echo '</optgroup>'; }
              $grupo = $s['area_slug'];
              echo '<optgroup label="' . h($s['area_nome']) . '">';
          } ?>
        <option value="<?= (int) $s['id'] ?>" <?= $assuntoId === (int) $s['id'] ? 'selected' : '' ?>><?= h($s['nome']) ?></option>
      <?php endforeach; if ($grupo !== null) { echo '</optgroup>'; } ?>
    </select>
  </div>
  <div class="campo">
    <label for="ordem">Ordenar por</label>
    <select id="ordem" name="ordem">
      <?php foreach (['ordem' => 'Ordem de estudo', 'titulo' => 'Título da aula', 'assunto' => 'Assunto', 'area' => 'Área', 'min' => 'Duração'] as $k => $rot): ?>
        <option value="<?= h($k) ?>" <?= $ordem === $k ? 'selected' : '' ?>><?= h($rot) ?></option>
      <?php endforeach; ?>
    </select>
  </div>
  <div class="campo">
    <label for="dir">Sentido</label>
    <select id="dir" name="dir">
      <option value="asc" <?= $dir === 'asc' ? 'selected' : '' ?>>Crescente</option>
      <option value="desc" <?= $dir === 'desc' ? 'selected' : '' ?>>Decrescente</option>
    </select>
  </div>
  <div class="campo campo--acao"><button class="btn" type="submit">Aplicar</button></div>
</form>

<?php if ($total > 0): ?>
  <p class="total" role="status">Mostrando <?= count($r['linhas']) ?> de <?= (int) $total ?> aulas</p>
<?php endif; ?>

<?php if ($total === 0): ?>
  <div class="aviso" role="status"><p><strong>Nenhuma aula encontrada com esses filtros.</strong></p><p><a class="btn btn--secundario" href="<?= h(u('biblioteca.php')) ?>">Limpar filtros</a></p></div>
<?php else: ?>
<div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-bib">
  <table class="tabela tabela--cartoes">
    <caption class="so-leitor" id="t-bib">Aulas publicadas</caption>
    <thead>
      <tr>
        <th scope="col"<?= aria_ordem('titulo', $ordem, $dir) ?>><a href="<?= h(link_ordem('titulo')) ?>">Aula</a></th>
        <th scope="col"<?= aria_ordem('assunto', $ordem, $dir) ?>><a href="<?= h(link_ordem('assunto')) ?>">Assunto</a></th>
        <th scope="col"<?= aria_ordem('area', $ordem, $dir) ?>><a href="<?= h(link_ordem('area')) ?>">Área</a></th>
        <th scope="col" class="num"<?= aria_ordem('min', $ordem, $dir) ?>><a href="<?= h(link_ordem('min')) ?>">Duração</a></th>
        <th scope="col">Status</th>
        <th scope="col"><span class="so-leitor">Ações</span></th>
      </tr>
    </thead>
    <tbody>
      <?php foreach ($r['linhas'] as $a): [$rot, $cls] = status_rotulo($status[$a['id']] ?? 'nova'); ?>
        <tr>
          <th scope="row" data-label="Aula"><?= h($a['titulo']) ?></th>
          <td data-label="Assunto"><a href="<?= h(u('biblioteca.php?assunto=' . (int) $a['assunto_id'])) ?>"><?= h($a['assunto_nome']) ?></a></td>
          <td data-label="Área"><?= h($a['area_nome']) ?></td>
          <td data-label="Duração" class="num"><?= $a['duracao_min'] === null ? '—' : (int) $a['duracao_min'] . ' min' ?></td>
          <td data-label="Status"><span class="chip <?= h($cls) ?>"><?= h($rot) ?></span></td>
          <td data-label="Ações"><a class="btn btn--sutil" href="<?= h(u('aula.php?id=' . (int) $a['id'])) ?>">Abrir<span class="so-leitor"> aula <?= h($a['titulo']) ?></span></a></td>
        </tr>
      <?php endforeach; ?>
    </tbody>
  </table>
</div>

<nav class="paginacao" aria-label="Paginação">
  <p>Página <?= $pagina ?> de <?= $paginas ?></p>
  <ul>
    <?php if ($pagina > 1): ?><li><a href="<?= h(link_pagina($pagina - 1)) ?>">Anterior</a></li><?php endif; ?>
    <?php for ($p = 1; $p <= $paginas; $p++): ?>
      <li><?php if ($p === $pagina): ?><span aria-current="page"><?= $p ?></span><?php else: ?><a href="<?= h(link_pagina($p)) ?>"><?= $p ?></a><?php endif; ?></li>
    <?php endfor; ?>
    <?php if ($pagina < $paginas): ?><li><a href="<?= h(link_pagina($pagina + 1)) ?>">Próxima</a></li><?php endif; ?>
  </ul>
</nav>
<?php endif; ?>
<?php fechar_app();
