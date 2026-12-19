<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$id = parametro_id('id');
$conta = $id > 0 ? conta_aluno($id) : null;   // contas de administração nunca chegam aqui
if ($conta === null) {
    http_response_code(404);
    abrir_app('Conta não encontrada', 'admin_contas');
    echo '<h1>Conta não encontrada</h1><p><a class="btn" href="' . h(u('admin/contas.php')) . '">Voltar para a lista</a></p>';
    fechar_app();
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    if (excluir_conta_aluno($id)) {
        flash('ok', 'Conta excluída: ' . $conta['email']);
    } else {
        flash('erro', 'Não foi possível excluir essa conta.');
    }
    redirecionar('admin/contas.php');
}

abrir_app('Excluir conta', 'admin_contas');
?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('admin/contas.php')) ?>">Gerenciar contas</a></li>
    <li aria-current="page">Excluir conta</li>
  </ol>
</nav>

<h1>Excluir esta conta?</h1>

<div class="aviso aviso--atencao" role="alert">
  <p><strong><?= h($conta['email']) ?></strong></p>
  <p>Apaga o nome, o e-mail e todo o progresso desta pessoa neste site. Não dá para desfazer. A conta do Google dela não é afetada, e ela pode entrar de novo e começar do zero.</p>
</div>

<form method="post" action="" class="acoes-form">
  <?= csrf_campo() ?>
  <button type="submit" class="btn btn--perigo btn--grande">Excluir conta</button>
  <a class="btn btn--secundario btn--grande" href="<?= h(u('admin/contas.php')) ?>">Cancelar</a>
</form>
<?php fechar_app();
