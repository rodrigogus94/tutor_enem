<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$id = parametro_id('id');
$assunto = $id > 0 ? obter_assunto($id) : null;
if ($assunto === null) {
    http_response_code(404);
    abrir_app('Assunto não encontrado', 'admin_assuntos');
    echo '<h1>Assunto não encontrado</h1><p><a class="btn" href="' . h(u('admin/assuntos.php')) . '">Voltar para a lista</a></p>';
    fechar_app();
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    if (excluir_assunto($id)) {
        flash('ok', 'Assunto excluído: ' . $assunto['nome']);
    } else {
        flash('erro', 'Não foi possível excluir: o assunto ainda tem aulas. Mude ou exclua as aulas antes.');
    }
    redirecionar('admin/assuntos.php');
}

abrir_app('Excluir assunto', 'admin_assuntos');
?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('admin/assuntos.php')) ?>">Gerenciar assuntos</a></li>
    <li aria-current="page">Excluir assunto</li>
  </ol>
</nav>

<h1>Excluir este assunto?</h1>

<div class="aviso aviso--atencao" role="alert">
  <p><strong><?= h($assunto['nome']) ?></strong> · <?= h($assunto['area_nome']) ?></p>
  <p>Esta ação não pode ser desfeita. Só é possível excluir assuntos sem aulas.</p>
</div>

<form method="post" action="" class="acoes-form">
  <?= csrf_campo() ?>
  <button type="submit" class="btn btn--perigo btn--grande">Excluir assunto</button>
  <a class="btn btn--secundario btn--grande" href="<?= h(u('admin/assuntos.php')) ?>">Cancelar</a>
</form>
<?php fechar_app();
