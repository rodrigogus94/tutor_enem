<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$contas = contas_lista();

abrir_app('Gerenciar contas', 'admin_contas');
echo flash_html();
?>
<div class="cabecalho-pagina">
  <h1>Gerenciar contas</h1>
</div>
<p class="meta">Contas de alunos que entraram pelo Google. Só o e-mail é mostrado. Excluir apaga a conta e todo o progresso dela (a pessoa pode entrar de novo e começar do zero).
Contas de administração não aparecem aqui.</p>

<?php if ($contas === []): ?>
  <div class="aviso" role="status"><p><strong>Nenhuma conta cadastrada ainda.</strong></p></div>
<?php else: ?>
  <p class="total" role="status"><?= count($contas) ?> <?= count($contas) === 1 ? 'conta' : 'contas' ?></p>
  <div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-contas">
    <table class="tabela tabela--cartoes">
      <caption class="so-leitor" id="t-contas">Contas de alunos</caption>
      <thead>
        <tr>
          <th scope="col">E-mail</th>
          <th scope="col"><span class="so-leitor">Ações</span></th>
        </tr>
      </thead>
      <tbody>
        <?php foreach ($contas as $c): ?>
          <tr>
            <th scope="row" data-label="E-mail"><?= h($c['email']) ?></th>
            <td data-label="Ações" class="acoes-linha">
              <a class="btn btn--sutil btn--perigo-texto" href="<?= h(u('admin/conta-excluir.php?id=' . $c['id'])) ?>">Excluir<span class="so-leitor"> a conta <?= h($c['email']) ?></span></a>
            </td>
          </tr>
        <?php endforeach; ?>
      </tbody>
    </table>
  </div>
<?php endif; ?>
<?php fechar_app();
