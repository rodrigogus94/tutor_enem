<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

exigir_admin();
header('Cache-Control: no-store');

$id = parametro_id('id');
$existente = null;
if (isset($_GET['id'])) {          // se veio ?id=, ele precisa ser válido e existir
    $existente = $id > 0 ? obter_aula($id) : null;
    if ($existente === null) {
        http_response_code(404);
        abrir_app('Aula não encontrada', 'admin_aulas');
        echo '<h1>Aula não encontrada</h1><p><a class="btn" href="' . h(u('admin/aulas.php')) . '">Voltar para a lista</a></p>';
        fechar_app();
        exit;
    }
}

$assuntos = assuntos_lista();
$erros = [];
$previaId = '';
$previaInicio = 0;

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    [$dados, $erros] = validar_aula($_POST);
    $acao = (string) ($_POST['acao'] ?? 'salvar');

    // Valores mostrados de volta no formulário: exatamente o que foi digitado.
    $v = [
        'titulo'      => (string) ($_POST['titulo'] ?? ''),
        'assunto_id'  => (string) ($_POST['assunto_id'] ?? ''),
        'link'        => (string) ($_POST['link'] ?? ''),
        'inicio_seg'  => (string) ($_POST['inicio_seg'] ?? ''),
        'duracao_min' => (string) ($_POST['duracao_min'] ?? ''),
        'canal'       => (string) ($_POST['canal'] ?? ''),
        'titulo_video' => (string) ($_POST['titulo_video'] ?? ''),
        'resumo'      => (string) ($_POST['resumo'] ?? ''),
        'ordem'       => (string) ($_POST['ordem'] ?? ''),
        'revisada'    => !empty($_POST['revisada']),
        'publicada'   => !empty($_POST['publicada']),
    ];

    if ($acao === 'previa') {
        // Na pré-visualização só importa o link do vídeo.
        $erros = isset($erros['link']) ? ['link' => $erros['link']] : [];
        $previaId = $dados['youtube_id'];
        $previaInicio = (int) $dados['inicio_seg'];
    } elseif ($erros === []) {
        if ($existente !== null) {
            atualizar_aula($id, $dados);
            flash('ok', 'Aula atualizada: ' . $dados['titulo']);
        } else {
            criar_aula($dados);
            flash('ok', 'Aula cadastrada: ' . $dados['titulo']);
        }
        redirecionar('admin/aulas.php');
    }
} elseif ($existente !== null) {
    $v = [
        'titulo'      => (string) $existente['titulo'],
        'assunto_id'  => (string) $existente['assunto_id'],
        'link'        => youtube_watch_url((string) $existente['youtube_id']),
        'inicio_seg'  => (int) $existente['inicio_seg'] > 0 ? (string) (int) $existente['inicio_seg'] : '',
        'duracao_min' => $existente['duracao_min'] === null ? '' : (string) (int) $existente['duracao_min'],
        'canal'       => (string) ($existente['canal'] ?? ''),
        'titulo_video' => (string) ($existente['titulo_video'] ?? ''),
        'resumo'      => (string) ($existente['resumo'] ?? ''),
        'ordem'       => (string) (int) $existente['ordem'],
        'revisada'    => (int) $existente['revisada'] === 1,
        'publicada'   => (int) $existente['publicada'] === 1,
    ];
    $previaId = (string) $existente['youtube_id'];
    $previaInicio = (int) $existente['inicio_seg'];
} else {
    $pre = parametro_id('assunto');   // vem do botão "Nova aula neste assunto"
    $v = ['titulo' => '', 'assunto_id' => $pre > 0 ? (string) $pre : '', 'link' => '', 'inicio_seg' => '', 'duracao_min' => '',
          'canal' => '', 'titulo_video' => '', 'resumo' => '', 'ordem' => '0', 'revisada' => false, 'publicada' => false];
}

$titulo = $existente !== null ? 'Editar aula' : 'Nova aula';
abrir_app($titulo, 'admin_aulas');

function attr_erro(array $erros, string $nome, string $dicaId = ''): string
{
    $ids = trim(($dicaId !== '' ? $dicaId . ' ' : '') . (isset($erros[$nome]) ? 'erro-' . $nome : ''));
    return ($ids !== '' ? ' aria-describedby="' . h($ids) . '"' : '') . (isset($erros[$nome]) ? ' aria-invalid="true"' : '');
}
?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('admin/aulas.php')) ?>">Gerenciar aulas</a></li>
    <li aria-current="page"><?= h($titulo) ?></li>
  </ol>
</nav>

<h1><?= h($titulo) ?></h1>

<?php if ($erros !== [] && ($_POST['acao'] ?? 'salvar') !== 'previa'): ?>
  <div class="aviso aviso--erro" role="alert">
    <p><strong>Corrija os campos indicados e salve de novo.</strong></p>
  </div>
<?php endif; ?>

<form method="post" action="" novalidate class="form-aula">
  <?= csrf_campo() ?>

  <div class="campo">
    <label for="titulo">Título da aula</label>
    <input id="titulo" name="titulo" type="text" required maxlength="160" value="<?= h($v['titulo']) ?>"<?= attr_erro($erros, 'titulo') ?>>
    <?= erro_campo($erros, 'titulo') ?>
  </div>

  <div class="campo">
    <label for="assunto_id">Assunto</label>
    <select id="assunto_id" name="assunto_id" required<?= attr_erro($erros, 'assunto_id', 'dica-assunto') ?>>
      <option value="">Escolha o assunto</option>
      <?php
      $grupo = null;
      foreach ($assuntos as $s):
          if ($grupo !== $s['area_slug']) {
              if ($grupo !== null) { echo '</optgroup>'; }
              $grupo = $s['area_slug'];
              echo '<optgroup label="' . h($s['area_nome']) . '">';
          } ?>
        <option value="<?= (int) $s['id'] ?>" <?= $v['assunto_id'] === (string) $s['id'] ? 'selected' : '' ?>><?= h($s['nome']) ?></option>
      <?php endforeach; if ($grupo !== null) { echo '</optgroup>'; } ?>
    </select>
    <p class="campo__dica" id="dica-assunto">A área da aula é a do assunto escolhido.</p>
    <?= erro_campo($erros, 'assunto_id') ?>
  </div>

  <div class="campo">
    <label for="link">Link do vídeo do YouTube</label>
    <input id="link" name="link" type="text" inputmode="url" required maxlength="300" autocomplete="off"
           placeholder="https://www.youtube.com/watch?v=..." value="<?= h($v['link']) ?>"<?= attr_erro($erros, 'link', 'dica-link') ?>>
    <p class="campo__dica" id="dica-link">Aceita o link do navegador, o link curto (youtu.be) ou só o código de 11 caracteres. Só o código do vídeo é guardado.</p>
    <?= erro_campo($erros, 'link') ?>
  </div>

  <?php if ($previaId !== ''): ?>
    <section class="previa" aria-labelledby="t-previa">
      <h2 id="t-previa">Pré-visualização do vídeo</h2>
      <?= youtube_player_html($previaId, $v['titulo'] !== '' ? $v['titulo'] : 'Pré-visualização', $previaInicio) ?>
    </section>
  <?php endif; ?>

  <div class="form-aula__linha">
    <div class="campo">
      <label for="inicio_seg">Início do vídeo (segundos)</label>
      <input id="inicio_seg" name="inicio_seg" type="number" inputmode="numeric" min="0" max="86400" value="<?= h($v['inicio_seg']) ?>"<?= attr_erro($erros, 'inicio_seg', 'dica-inicio') ?>>
      <p class="campo__dica" id="dica-inicio">Opcional. Em branco, usa o tempo do link (se houver).</p>
      <?= erro_campo($erros, 'inicio_seg') ?>
    </div>
    <div class="campo">
      <label for="duracao_min">Duração (minutos)</label>
      <input id="duracao_min" name="duracao_min" type="number" inputmode="numeric" min="1" max="600" value="<?= h($v['duracao_min']) ?>"<?= attr_erro($erros, 'duracao_min') ?>>
      <?= erro_campo($erros, 'duracao_min') ?>
    </div>
    <div class="campo">
      <label for="ordem">Ordem no assunto</label>
      <input id="ordem" name="ordem" type="number" inputmode="numeric" min="0" max="9999" value="<?= h($v['ordem']) ?>"<?= attr_erro($erros, 'ordem', 'dica-ordem') ?>>
      <p class="campo__dica" id="dica-ordem">Menor número aparece primeiro.</p>
      <?= erro_campo($erros, 'ordem') ?>
    </div>
  </div>

  <div class="form-aula__linha">
    <div class="campo">
      <label for="canal">Canal do YouTube</label>
      <input id="canal" name="canal" type="text" maxlength="200" value="<?= h($v['canal']) ?>"<?= attr_erro($erros, 'canal') ?>>
      <?= erro_campo($erros, 'canal') ?>
    </div>
    <div class="campo">
      <label for="titulo_video">Título original do vídeo</label>
      <input id="titulo_video" name="titulo_video" type="text" maxlength="300" value="<?= h($v['titulo_video']) ?>"<?= attr_erro($erros, 'titulo_video') ?>>
      <?= erro_campo($erros, 'titulo_video') ?>
    </div>
  </div>

  <div class="campo">
    <label for="resumo">Resumo da aula</label>
    <textarea id="resumo" name="resumo" maxlength="5000"<?= attr_erro($erros, 'resumo') ?>><?= h($v['resumo']) ?></textarea>
    <?= erro_campo($erros, 'resumo') ?>
  </div>

  <div class="campo campo--check">
    <input id="revisada" name="revisada" type="checkbox" value="1" <?= $v['revisada'] ? 'checked' : '' ?> aria-describedby="dica-revisada">
    <label for="revisada">Vídeo revisado por uma pessoa</label>
    <p class="campo__dica" id="dica-revisada">Marque só depois de assistir ao vídeo e conferir o conteúdo. Sem isso, a aula mostra o aviso "ainda não revisado".</p>
  </div>

  <div class="campo campo--check">
    <input id="publicada" name="publicada" type="checkbox" value="1" <?= $v['publicada'] ? 'checked' : '' ?>>
    <label for="publicada">Publicada (visível para os alunos)</label>
  </div>

  <div class="acoes-form">
    <button type="submit" name="acao" value="salvar" class="btn btn--grande">Salvar aula</button>
    <button type="submit" name="acao" value="previa" class="btn btn--secundario btn--grande">Pré-visualizar vídeo</button>
    <a class="btn btn--sutil btn--grande" href="<?= h(u('admin/aulas.php')) ?>">Cancelar</a>
  </div>
</form>
<?php fechar_app();
