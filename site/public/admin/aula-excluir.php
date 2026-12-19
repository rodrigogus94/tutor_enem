<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$id = parametro_id('id');
$aula = $id > 0 ? obter_aula($id) : null;
if ($aula === null) {
    http_response_code(404);
    abrir_app('Aula não encontrada', 'admin_aulas');
    echo '<h1>Aula não encontrada</h1><p><a class="btn" href="' . h(u('admin/aulas.php')) . '">Voltar para a lista</a></p>';
    fechar_app();
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    excluir_aula($id);
    flash('ok', 'Aula excluída: ' . $aula['titulo']);
    redirecionar('admin/aulas.php');
}

abrir_app('Excluir aula', 'admin_aulas');
?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('admin/aulas.php')) ?>">Gerenciar aulas</a></li>
    <li aria-current="page">Excluir aula</li>
  </ol>
</nav>

<h1>Excluir esta aula?</h1>

<div class="aviso aviso--atencao" role="alert">
  <p><strong><?= h($aula['titulo']) ?></strong> · <?= h($aula['area_nome']) ?> · <?= h($aula['assunto_nome']) ?></p>
  <p>Esta ação não pode ser desfeita. Se você só quer esconder a aula dos alunos, edite-a e desmarque "Publicada".</p>
</div>

<form method="post" action="" class="acoes-form">
  <?= csrf_campo() ?>
  <button type="submit" class="btn btn--perigo btn--grande">Excluir aula</button>
  <a class="btn btn--secundario btn--grande" href="<?= h(u('admin/aulas.php')) ?>">Cancelar</a>
  <a class="btn btn--sutil btn--grande" href="<?= h(u('admin/aula-form.php?id=' . (int) $aula['id'])) ?>">Editar em vez de excluir</a>
</form>
<?php fechar_app();
