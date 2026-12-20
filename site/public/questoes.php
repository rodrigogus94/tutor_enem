<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

$modo = questoes_modo();                       // 'app' (app local, adaptativo), 'interno' (questões do próprio site) ou null
abrir_app('Questões', 'questoes');
echo flash_html();
$ordemAreas = ['matematica' => 'MT', 'natureza' => 'CN', 'humanas' => 'CH', 'linguagens' => 'LC'];
?>
<h1><span class="marca-texto">Questões do Enem</span></h1>
<?php if ($modo === null): ?>
  <div class="aviso" role="status"><p>As questões ainda não estão disponíveis neste servidor (o arquivo de questões não foi carregado e o app de questões não está ligado).
    As aulas, os textos de apoio e o chat de dúvidas continuam funcionando normalmente.</p></div>
<?php else:
    $interno = $modo === 'interno';
    $porArea = $interno ? questoes_do_site_por_area() : questoes_por_area();
    $escolhidas = [];
    foreach ((array) ($_GET['areas'] ?? []) as $a) {
        if (is_string($a) && isset(PRATICA_AREAS[$a])) {
            $escolhidas[$a] = true;
        }
    }
    $n = in_array((int) ($_GET['n'] ?? 0), PRATICA_QUANTIDADES, true) ? (int) $_GET['n'] : 10;
    $enviado = isset($_GET['areas']) || isset($_GET['n']);
    $marcar = !$enviado ? array_flip(array_keys(PRATICA_AREAS)) : $escolhidas;       // na primeira visita, todas as áreas vêm marcadas
    $irApp = $interno ? '' : questoes_url(['areas' => array_keys($escolhidas), 'n' => $n, 'voltar' => u('questoes.php'), 'titulo' => 'Questões por área']);
    $logado = progresso_ativo();
    $uid = $logado ? usuario_progresso_id() : null;
    $resumo = ($interno && $uid !== null) ? questoes_historico_resumo($uid) : null;
?>
  <p class="lead">Escolha o que quer resolver agora.
    <?= $interno ? 'As questões são as provas do Enem, com o gabarito e a fonte em cada uma. O seu histórico de acertos fica guardado na sua conta.'
                 : 'As questões abrem no app de questões; ele ajusta a dificuldade ao seu nível e guarda o seu progresso. Quando terminar, ele traz você de volta.' ?></p>
  <?php if ($interno && !$logado): ?>
    <div class="aviso" role="status"><p>Para praticar e guardar o seu histórico, <a href="<?= h(u('entrar.php')) ?>">entre na sua conta</a> ou <a href="<?= h(u('cadastrar.php')) ?>">crie uma</a> (pode ser com o Google).</p></div>
  <?php endif; ?>
  <?php if ($resumo !== null && $resumo['total'] > 0): ?>
    <p class="aviso" role="status"><strong>O seu histórico:</strong> <?= $resumo['total'] ?> questões respondidas, <?= (int) round(100 * $resumo['acertos'] / $resumo['total']) ?>% de acertos<?php
        $partes = [];
        foreach (PRATICA_AREAS as $sigla => $nome) {
            if (isset($resumo['areas'][$sigla])) {
                $partes[] = $nome . ' ' . (int) round(100 * $resumo['areas'][$sigla]['ok'] / $resumo['areas'][$sigla]['n']) . '% (' . $resumo['areas'][$sigla]['n'] . ')';
            }
        }
        echo $partes === [] ? '' : ' · ' . h(implode(' · ', $partes)); ?>.</p>
  <?php endif; ?>

  <section class="bloco" aria-labelledby="t-areas">
    <h2 id="t-areas">1. Por área do conhecimento</h2>
    <form method="get" action="<?= h($interno ? u('praticar.php') : u('questoes.php')) ?>" class="form-questoes"<?php if (!$interno): ?> data-ir-app="<?= h(questoes_url([])) ?>" data-voltar="<?= h(u('questoes.php')) ?>"<?php endif; ?>>
      <fieldset>
        <legend>Marque uma ou mais áreas</legend>
        <?php foreach ($ordemAreas as $sigla): ?>
          <label class="opcao">
            <input type="checkbox" name="areas[]" value="<?= h($sigla) ?>"<?= isset($marcar[$sigla]) ? ' checked' : '' ?>>
            <span><?= h(PRATICA_AREAS[$sigla]) ?><?php if (isset($porArea[$sigla])): ?> <span class="meta">(<?= (int) $porArea[$sigla] ?> questões)</span><?php endif; ?></span>
          </label>
        <?php endforeach; ?>
      </fieldset>
      <p>
        <label for="q-n">Quantas questões nesta rodada?</label>
        <select id="q-n" name="n">
          <?php foreach (PRATICA_QUANTIDADES as $op): ?><option value="<?= $op ?>"<?= $op === $n ? ' selected' : '' ?>><?= $op ?> questões</option><?php endforeach; ?>
        </select>
      </p>
      <?php if ($interno): ?><input type="hidden" name="voltar" value="<?= h(u('questoes.php')) ?>"><?php endif; ?>
      <p><button type="submit" class="btn">Começar a praticar</button></p>
    </form>
    <?php if (!$interno && $escolhidas !== []): ?>
      <p class="aviso" role="status">Áreas escolhidas: <?= h(implode(', ', array_map(fn ($a) => PRATICA_AREAS[$a], array_keys($escolhidas)))) ?>.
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
        <summary><?= h(PRATICA_AREAS[$sigla]) ?></summary>
        <ul class="assuntos-lista">
        <?php foreach ($porAreaAssuntos[$slug] as $s):
            $chaves = chaves_do_assunto($slug, (string) $s['slug'], (int) $s['id']);
            $qtd = $interno ? questoes_do_site_das_habilidades($chaves) : questoes_das_habilidades($chaves);
            $link = link_pratica_assunto($slug, (string) $s['slug'], (int) $s['id'], (string) $s['nome'], u('questoes.php'), null, 5);
            if ($chaves === [] || $qtd === 0 || $link === null) { continue; } ?>
          <li>
            <span><?= h($s['nome']) ?><?php if ($qtd !== null): ?> <span class="meta">(<?= $qtd ?> questões no banco)</span><?php endif; ?></span>
            <a class="btn btn--secundario" href="<?= h($link) ?>"<?= $interno ? '' : ' rel="noopener"' ?>>5 questões<span class="so-leitor"> sobre <?= h($s['nome']) ?></span></a>
          </li>
        <?php endforeach; ?>
        </ul>
      </details>
    <?php endforeach; ?>
    <p class="meta">A ligação entre o assunto e as habilidades é uma sugestão deste projeto, ainda não conferida por um professor. Redação não tem questões de múltipla escolha.
      <?php if ($interno): ?>Questões das provas do Enem (Inep), reproduzidas aqui para estudo, com a fonte em cada uma.<?php endif; ?></p>
  </section>
<?php endif;
fechar_app();
