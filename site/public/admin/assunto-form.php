<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$id = parametro_id('id');
$existente = null;
if (isset($_GET['id'])) {
    $existente = $id > 0 ? obter_assunto($id) : null;
    if ($existente === null) {
        http_response_code(404);
        abrir_app('Assunto não encontrado', 'admin_assuntos');
        echo '<h1>Assunto não encontrado</h1><p><a class="btn" href="' . h(u('admin/assuntos.php')) . '">Voltar para a lista</a></p>';
        fechar_app();
        exit;
    }
}

$areas = areas_lista();
$erros = [];

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    [$dados, $erros] = validar_assunto($_POST, $existente !== null ? $id : null);
    $v = [
        'nome'      => (string) ($_POST['nome'] ?? ''),
        'area_id'   => (string) ($_POST['area_id'] ?? ''),
        'slug'      => (string) ($_POST['slug'] ?? ''),
        'descricao' => (string) ($_POST['descricao'] ?? ''),
        'texto'     => (string) ($_POST['texto'] ?? ''),
        'ordem'     => (string) ($_POST['ordem'] ?? ''),
    ];
    if ($erros === []) {
        if ($existente !== null) {
            atualizar_assunto($id, $dados);
            flash('ok', 'Assunto atualizado: ' . $dados['nome']);
        } else {
            criar_assunto($dados);
            flash('ok', 'Assunto cadastrado: ' . $dados['nome']);
        }
        redirecionar('admin/assuntos.php');
    }
} elseif ($existente !== null) {
    $v = [
        'nome'      => (string) $existente['nome'],
        'area_id'   => (string) $existente['area_id'],
        'slug'      => (string) $existente['slug'],
        'descricao' => (string) ($existente['descricao'] ?? ''),
        'texto'     => (string) ($existente['texto'] ?? ''),
        'ordem'     => (string) (int) $existente['ordem'],
    ];
} else {
    $v = ['nome' => '', 'area_id' => '', 'slug' => '', 'descricao' => '', 'texto' => '', 'ordem' => '0'];
}

function attr_erro(array $erros, string $nome, string $dicaId = ''): string
{
    $ids = trim(($dicaId !== '' ? $dicaId . ' ' : '') . (isset($erros[$nome]) ? 'erro-' . $nome : ''));
    return ($ids !== '' ? ' aria-describedby="' . h($ids) . '"' : '') . (isset($erros[$nome]) ? ' aria-invalid="true"' : '');
}

$titulo = $existente !== null ? 'Editar assunto' : 'Novo assunto';
abrir_app($titulo, 'admin_assuntos');
?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('admin/assuntos.php')) ?>">Gerenciar assuntos</a></li>
    <li aria-current="page"><?= h($titulo) ?></li>
  </ol>
</nav>

<h1><?= h($titulo) ?></h1>

<?php if ($erros !== []): ?>
  <div class="aviso aviso--erro" role="alert"><p><strong>Corrija os campos indicados e salve de novo.</strong></p></div>
<?php endif; ?>

<form method="post" action="" novalidate class="form-aula">
  <?= csrf_campo() ?>

  <div class="campo">
    <label for="nome">Nome do assunto</label>
    <input id="nome" name="nome" type="text" required maxlength="160" value="<?= h($v['nome']) ?>"<?= attr_erro($erros, 'nome') ?>>
    <?= erro_campo($erros, 'nome') ?>
  </div>

  <div class="campo">
    <label for="area_id">Área</label>
    <select id="area_id" name="area_id" required<?= attr_erro($erros, 'area_id', $existente !== null ? 'dica-area' : '') ?>>
      <option value="">Escolha a área</option>
      <?php foreach ($areas as $a): ?>
        <option value="<?= (int) $a['id'] ?>" <?= $v['area_id'] === (string) $a['id'] ? 'selected' : '' ?>><?= h($a['nome']) ?></option>
      <?php endforeach; ?>
    </select>
    <?php if ($existente !== null): ?><p class="campo__dica" id="dica-area">Mudar a área leva junto todas as aulas deste assunto.</p><?php endif; ?>
    <?= erro_campo($erros, 'area_id') ?>
  </div>

  <div class="campo">
    <label for="slug">Endereço (opcional)</label>
    <input id="slug" name="slug" type="text" maxlength="80" value="<?= h($v['slug']) ?>"<?= attr_erro($erros, 'slug', 'dica-slug') ?>>
    <p class="campo__dica" id="dica-slug">Em branco, é gerado a partir do nome. Só letras minúsculas, números e hífen.</p>
    <?= erro_campo($erros, 'slug') ?>
  </div>

  <div class="campo">
    <label for="descricao">Descrição</label>
    <textarea id="descricao" name="descricao" maxlength="500"<?= attr_erro($erros, 'descricao') ?>><?= h($v['descricao']) ?></textarea>
    <?= erro_campo($erros, 'descricao') ?>
  </div>

  <div class="campo">
    <label for="texto">Texto de apoio (opcional)</label>
    <textarea id="texto" name="texto" rows="14" maxlength="9000"<?= attr_erro($erros, 'texto', 'dica-texto') ?>><?= h($v['texto']) ?></textarea>
    <p class="campo__dica" id="dica-texto">Aparece em &ldquo;Sobre o assunto&rdquo;. Parágrafos separados por linha em branco; <code>## Título</code>, <code>- item</code>, <code>1. item</code>, <code>&gt; destaque</code>, <code>**negrito**</code>.</p>
    <?= erro_campo($erros, 'texto') ?>
  </div>

  <div class="campo">
    <label for="ordem">Ordem na área</label>
    <input id="ordem" name="ordem" type="number" inputmode="numeric" min="0" max="9999" value="<?= h($v['ordem']) ?>"<?= attr_erro($erros, 'ordem', 'dica-ordem') ?>>
    <p class="campo__dica" id="dica-ordem">Menor número aparece primeiro.</p>
    <?= erro_campo($erros, 'ordem') ?>
  </div>

  <div class="acoes-form">
    <button type="submit" class="btn btn--grande">Salvar assunto</button>
    <a class="btn btn--sutil btn--grande" href="<?= h(u('admin/assuntos.php')) ?>">Cancelar</a>
  </div>
</form>
<?php fechar_app();
