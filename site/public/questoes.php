<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

abrir_app('Questões', 'questoes');
$nomes = ['MT' => 'Matemática', 'LC' => 'Linguagens', 'CN' => 'Ciências da Natureza', 'CH' => 'Ciências Humanas'];
$ordemAreas = ['matematica' => 'MT', 'natureza' => 'CN', 'humanas' => 'CH', 'linguagens' => 'LC'];
?>
<h1><span class="marca-texto">Questões do Enem</span></h1>
<?php if (!questoes_disponiveis()): ?>
  <div class="aviso" role="status"><p>As questões ficam no <strong>app de questões</strong>, que roda no computador de quem estuda (cada pessoa tem o seu histórico e o seu nível).
    Nesta versão do site o app não está ligado. As aulas, os textos de apoio e o chat de dúvidas continuam funcionando normalmente.</p></div>
<?php else:
    $porArea = questoes_por_area();
    $escolhidas = [];
    foreach ((array) ($_GET['areas'] ?? []) as $a) {
        if (is_string($a) && isset($nomes[$a])) {
            $escolhidas[$a] = true;
        }
    }
    $n = in_array((int) ($_GET['n'] ?? 0), [5, 10, 20], true) ? (int) $_GET['n'] : 10;
    $enviado = isset($_GET['areas']) || isset($_GET['n']);
    $marcar = !$enviado ? array_flip(array_keys($nomes)) : $escolhidas;       // na primeira visita, todas as áreas vêm marcadas
    $irApp = questoes_url(['areas' => array_keys($escolhidas), 'n' => $n, 'voltar' => u('questoes.php'), 'titulo' => 'Questões por área']);
?>
  <p class="lead">Escolha o que quer resolver agora. As questões abrem no app de questões; ele ajusta a dificuldade ao seu nível e guarda o seu progresso. Quando terminar, ele traz você de volta.</p>

  <section class="bloco" aria-labelledby="t-areas">
    <h2 id="t-areas">1. Por área do conhecimento</h2>
    <form method="get" action="<?= h(u('questoes.php')) ?>" data-ir-app="<?= h(questoes_url([])) ?>" data-voltar="<?= h(u('questoes.php')) ?>" class="form-questoes">
      <fieldset>
        <legend>Marque uma ou mais áreas</legend>
        <?php foreach ($ordemAreas as $sigla): ?>
          <label class="opcao">
            <input type="checkbox" name="areas[]" value="<?= h($sigla) ?>"<?= isset($marcar[$sigla]) ? ' checked' : '' ?>>
            <span><?= h($nomes[$sigla]) ?><?php if (isset($porArea[$sigla])): ?> <span class="meta">(<?= (int) $porArea[$sigla] ?> questões)</span><?php endif; ?></span>
          </label>
        <?php endforeach; ?>
      </fieldset>
      <p>
        <label for="q-n">Quantas questões nesta rodada?</label>
        <select id="q-n" name="n">
          <?php foreach ([5, 10, 20] as $op): ?><option value="<?= $op ?>"<?= $op === $n ? ' selected' : '' ?>><?= $op ?> questões</option><?php endforeach; ?>
        </select>
      </p>
      <p><button type="submit" class="btn">Começar a praticar</button></p>
    </form>
    <?php if ($escolhidas !== []): ?>
      <p class="aviso aviso--info" role="status">Áreas escolhidas: <?= h(implode(', ', array_map(fn ($a) => $nomes[$a], array_keys($escolhidas)))) ?>.
        <a class="btn btn--secundario" href="<?= h($irApp) ?>" rel="noopener">Abrir o app de questões</a></p>
    <?php endif; ?>
  </section>

  <section class="bloco" aria-labelledby="t-assuntos">
    <h2 id="t-assuntos">2. Por assunto</h2>
    <p>Acabou de estudar um assunto e quer fixar? Escolha abaixo: são 5 questões ligadas às habilidades desse assunto.</p>
    <?php
    $porAreaAssuntos = [];
    foreach (assuntos_lista(false) as $s) {
        $porAreaAssuntos[$s['area_slug']][] = $s;
    }
    foreach ($ordemAreas as $slug => $sigla):
        if (empty($porAreaAssuntos[$slug])) { continue; } ?>
      <details class="assuntos-grupo"<?= $slug === 'matematica' ? ' open' : '' ?>>
        <summary><?= h($nomes[$sigla]) ?></summary>
        <ul class="assuntos-lista">
        <?php foreach ($porAreaAssuntos[$slug] as $s):
            $chaves = chaves_do_assunto($slug, (string) $s['slug'], (int) $s['id']);
            $qtd = questoes_das_habilidades($chaves);
            if ($chaves === [] || $qtd === 0) { continue; }
            $link = questoes_url(['habilidades' => $chaves, 'n' => 5, 'titulo' => $s['nome'], 'voltar' => u('questoes.php')]); ?>
          <li>
            <span><?= h($s['nome']) ?><?php if ($qtd !== null): ?> <span class="meta">(<?= $qtd ?> questões no banco)</span><?php endif; ?></span>
            <a class="btn btn--secundario" href="<?= h($link) ?>" rel="noopener">5 questões<span class="so-leitor"> sobre <?= h($s['nome']) ?></span></a>
          </li>
        <?php endforeach; ?>
        </ul>
      </details>
    <?php endforeach; ?>
    <p class="meta">A ligação entre o assunto e as habilidades é uma sugestão deste projeto, ainda não conferida por um professor. Redação não tem questões de múltipla escolha.</p>
  </section>
<?php endif;
fechar_app();
