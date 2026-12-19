<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$assuntos = assuntos_lista();

abrir_app('Gerenciar assuntos', 'admin_assuntos');
echo flash_html();
?>
<div class="cabecalho-pagina">
  <h1>Gerenciar assuntos</h1>
  <a class="btn" href="<?= h(u('admin/assunto-form.php')) ?>">Novo assunto</a>
</div>
<p class="meta">Cada aula (vídeo) pertence a um assunto, e cada assunto a uma área. As habilidades da Matriz ligadas a cada assunto vêm do arquivo de conteúdo do projeto.</p>

<?php if ($assuntos === []): ?>
  <div class="aviso"><p><strong>Nenhum assunto cadastrado.</strong></p></div>
<?php else: ?>
<div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-ass">
  <table class="tabela tabela--cartoes">
    <caption class="so-leitor" id="t-ass">Assuntos cadastrados</caption>
    <thead>
      <tr>
        <th scope="col">Assunto</th>
        <th scope="col">Área</th>
        <th scope="col" class="num">Ordem</th>
        <th scope="col" class="num">Aulas</th>
        <th scope="col"><span class="so-leitor">Ações</span></th>
      </tr>
    </thead>
    <tbody>
      <?php foreach ($assuntos as $s): ?>
        <tr>
          <th scope="row" data-label="Assunto"><?= h($s['nome']) ?></th>
          <td data-label="Área"><?= h($s['area_nome']) ?></td>
          <td data-label="Ordem" class="num"><?= (int) $s['ordem'] ?></td>
          <td data-label="Aulas" class="num"><?= (int) $s['aulas_publicadas'] ?> de <?= (int) $s['aulas_total'] ?> publicadas</td>
          <td data-label="Ações" class="acoes-linha">
            <a class="btn btn--sutil" href="<?= h(u('admin/aulas.php?assunto=' . (int) $s['id'])) ?>">Ver aulas<span class="so-leitor"> de <?= h($s['nome']) ?></span></a>
            <a class="btn btn--sutil" href="<?= h(u('admin/assunto-form.php?id=' . (int) $s['id'])) ?>">Editar<span class="so-leitor"> o assunto <?= h($s['nome']) ?></span></a>
            <?php if ((int) $s['aulas_total'] === 0): ?>
              <a class="btn btn--sutil btn--perigo-texto" href="<?= h(u('admin/assunto-excluir.php?id=' . (int) $s['id'])) ?>">Excluir<span class="so-leitor"> o assunto <?= h($s['nome']) ?></span></a>
            <?php endif; ?>
          </td>
        </tr>
      <?php endforeach; ?>
    </tbody>
  </table>
</div>
<?php endif; ?>
<?php fechar_app();
