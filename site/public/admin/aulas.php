<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$areas = areas_lista();
$q = trim((string) ($_GET['q'] ?? ''));
$areaF = (int) ($_GET['area'] ?? 0);
if (!in_array($areaF, array_map(fn ($a) => (int) $a['id'], $areas), true)) { $areaF = 0; }
$assuntosTodos = assuntos_lista();
$assuntoF = (int) ($_GET['assunto'] ?? 0);
if (!in_array($assuntoF, array_map(fn ($s) => (int) $s['id'], $assuntosTodos), true)) { $assuntoF = 0; }
$pubF = (string) ($_GET['pub'] ?? '');
if (!in_array($pubF, ['0', '1'], true)) { $pubF = ''; }
$ordem = array_key_exists($_GET['ordem'] ?? '', ORDENACAO_AULAS) ? (string) $_GET['ordem'] : 'atualizada';
$dir = (($_GET['dir'] ?? 'desc') === 'asc') ? 'asc' : 'desc';

$r = buscar_aulas(
    ['q' => $q, 'area_id' => $areaF, 'assunto_id' => $assuntoF, 'publicada' => $pubF === '' ? null : (int) $pubF],
    $ordem, $dir, (int) ($_GET['pagina'] ?? 1), 10
);

function adm_link(array $troca): string
{
    $p = array_merge($_GET, $troca);
    return u('admin/aulas.php') . '?' . http_build_query($p);
}
function adm_ordem(string $col, string $ordem, string $dir): string
{
    $novo = ($ordem === $col && $dir === 'asc') ? 'desc' : 'asc';
    return adm_link(['ordem' => $col, 'dir' => $novo, 'pagina' => 1]);
}
function adm_sort(string $col, string $ordem, string $dir): string
{
    return $col === $ordem ? ' aria-sort="' . ($dir === 'asc' ? 'ascending' : 'descending') . '"' : '';
}

abrir_app('Gerenciar aulas', 'admin_aulas');
echo flash_html();
?>
<div class="cabecalho-pagina">
  <h1>Gerenciar aulas</h1>
  <a class="btn" href="<?= h(u('admin/aula-form.php')) ?>">Nova aula</a>
</div>

<form method="get" class="filtros" aria-label="Filtrar aulas">
  <div class="campo">
    <label for="q">Buscar por aula ou assunto</label>
    <input id="q" name="q" type="search" value="<?= h($q) ?>" maxlength="100">
  </div>
  <div class="campo">
    <label for="area">Área</label>
    <select id="area" name="area">
      <option value="0">Todas</option>
      <?php foreach ($areas as $a): ?>
        <option value="<?= (int) $a['id'] ?>" <?= $areaF === (int) $a['id'] ? 'selected' : '' ?>><?= h($a['nome']) ?></option>
      <?php endforeach; ?>
    </select>
  </div>
  <div class="campo">
    <label for="assunto">Assunto</label>
    <select id="assunto" name="assunto">
      <option value="0">Todos</option>
      <?php foreach ($assuntosTodos as $s): ?>
        <option value="<?= (int) $s['id'] ?>" <?= $assuntoF === (int) $s['id'] ? 'selected' : '' ?>><?= h($s['area_nome'] . ' · ' . $s['nome']) ?></option>
      <?php endforeach; ?>
    </select>
  </div>
  <div class="campo">
    <label for="pub">Situação</label>
    <select id="pub" name="pub">
      <option value="">Todas</option>
      <option value="1" <?= $pubF === '1' ? 'selected' : '' ?>>Publicadas</option>
      <option value="0" <?= $pubF === '0' ? 'selected' : '' ?>>Rascunhos</option>
    </select>
  </div>
  <div class="campo campo--acao"><button class="btn" type="submit">Filtrar</button></div>
</form>

<?php if ($r['total'] > 0): ?>
  <p class="total" role="status">Mostrando <?= count($r['linhas']) ?> de <?= (int) $r['total'] ?> aulas</p>
<?php endif; ?>

<?php if ($r['total'] === 0): ?>
  <div class="aviso" role="status">
    <p><strong>Nenhuma aula encontrada com esses filtros.</strong></p>
    <p><a class="btn btn--secundario" href="<?= h(u('admin/aulas.php')) ?>">Limpar filtros</a>
       <a class="btn" href="<?= h(u('admin/aula-form.php')) ?>">Cadastrar a primeira aula</a></p>
  </div>
<?php else: ?>
<div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-adm">
  <table class="tabela tabela--cartoes">
    <caption class="so-leitor" id="t-adm">Aulas cadastradas</caption>
    <thead>
      <tr>
        <th scope="col"<?= adm_sort('titulo', $ordem, $dir) ?>><a href="<?= h(adm_ordem('titulo', $ordem, $dir)) ?>">Aula</a></th>
        <th scope="col"<?= adm_sort('assunto', $ordem, $dir) ?>><a href="<?= h(adm_ordem('assunto', $ordem, $dir)) ?>">Assunto</a></th>
        <th scope="col"<?= adm_sort('area', $ordem, $dir) ?>><a href="<?= h(adm_ordem('area', $ordem, $dir)) ?>">Área</a></th>
        <th scope="col" class="num"<?= adm_sort('min', $ordem, $dir) ?>><a href="<?= h(adm_ordem('min', $ordem, $dir)) ?>">Duração</a></th>
        <th scope="col" class="num"<?= adm_sort('ordem', $ordem, $dir) ?>><a href="<?= h(adm_ordem('ordem', $ordem, $dir)) ?>">Ordem</a></th>
        <th scope="col">Situação</th>
        <th scope="col"><span class="so-leitor">Ações</span></th>
      </tr>
    </thead>
    <tbody>
      <?php foreach ($r['linhas'] as $a): ?>
        <tr>
          <th scope="row" data-label="Aula"><?= h($a['titulo']) ?></th>
          <td data-label="Assunto"><?= h($a['assunto_nome']) ?></td>
          <td data-label="Área"><?= h($a['area_nome']) ?></td>
          <td data-label="Duração" class="num"><?= $a['duracao_min'] === null ? '—' : (int) $a['duracao_min'] . ' min' ?></td>
          <td data-label="Ordem" class="num"><?= (int) $a['ordem'] ?></td>
          <td data-label="Situação">
            <?php if ((int) $a['publicada'] === 1): ?><span class="chip chip--ok">Publicada</span>
            <?php else: ?><span class="chip chip--aviso">Rascunho</span><?php endif; ?>
            <?php if ((int) $a['revisada'] === 0): ?><span class="chip">Não revisada</span><?php endif; ?>
          </td>
          <td data-label="Ações" class="acoes-linha">
            <a class="btn btn--sutil" href="<?= h(u('admin/aula-form.php?id=' . (int) $a['id'])) ?>">Editar<span class="so-leitor"> a aula <?= h($a['titulo']) ?></span></a>
            <a class="btn btn--sutil btn--perigo-texto" href="<?= h(u('admin/aula-excluir.php?id=' . (int) $a['id'])) ?>">Excluir<span class="so-leitor"> a aula <?= h($a['titulo']) ?></span></a>
          </td>
        </tr>
      <?php endforeach; ?>
    </tbody>
  </table>
</div>

<nav class="paginacao" aria-label="Paginação">
  <p>Página <?= (int) $r['pagina'] ?> de <?= (int) $r['paginas'] ?></p>
  <ul>
    <?php if ($r['pagina'] > 1): ?><li><a href="<?= h(adm_link(['pagina' => $r['pagina'] - 1])) ?>">Anterior</a></li><?php endif; ?>
    <?php for ($p = 1; $p <= $r['paginas']; $p++): ?>
      <li><?php if ($p === $r['pagina']): ?><span aria-current="page"><?= $p ?></span><?php else: ?><a href="<?= h(adm_link(['pagina' => $p])) ?>"><?= $p ?></a><?php endif; ?></li>
    <?php endfor; ?>
    <?php if ($r['pagina'] < $r['paginas']): ?><li><a href="<?= h(adm_link(['pagina' => $r['pagina'] + 1])) ?>">Próxima</a></li><?php endif; ?>
  </ul>
</nav>
<?php endif; ?>
<?php fechar_app();
