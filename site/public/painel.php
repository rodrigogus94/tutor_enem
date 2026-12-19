<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

$continuar = aula_para_continuar();
$statusContinuar = $continuar !== null ? status_aula((int) $continuar['id']) : 'nova';
$prog = progresso_por_area();
$areas = areas_lista();
$totalAulas = array_sum(array_column($prog, 'total'));
$totalFeitas = array_sum(array_column($prog, 'feitas'));
$plano = plano_proximos_dias(3);
$provoes = provoes_recentes(5);
$pratica = pratica_resumo();
$linkApp = (string) config('app_url');

abrir_app('Painel', 'painel');
echo flash_html();
?>
<?php $usuarioDica = usuario_atual(); if (dica_google_visivel($usuarioDica)): ?>
<aside class="aviso aviso--dica" aria-labelledby="t-dica">
  <h2 id="t-dica">Recomendamos conectar a sua conta ao Google</h2>
  <ul>
    <li><strong>Mais segurança:</strong> o Google confirma que o e-mail é mesmo seu e protege o acesso, inclusive com a verificação em duas etapas, se você a usa.</li>
    <li><strong>Entrada com um clique</strong>, sem depender de lembrar a senha. (Aqui não há "esqueci a senha".)</li>
    <li><strong>Lembretes por e-mail</strong> com a aula do dia, que só contas conectadas ao Google podem receber.</li>
    <li><strong>Você não perde nada:</strong> o seu progresso continua o mesmo, desde que use a conta do Google com o e-mail <strong><?= h($usuarioDica['email']) ?></strong>.</li>
  </ul>
  <div class="aula__acoes">
    <a class="btn" href="<?= h(u('google-entrar.php')) ?>">Conectar com o Google</a>
    <form method="post" action="<?= h(u('dica-google.php')) ?>" class="aula__form">
      <?= csrf_campo() ?>
      <button type="submit" class="btn btn--sutil">Agora não</button>
    </form>
  </div>
</aside>
<?php endif; ?>

<h1>Painel</h1>
<p class="subtitulo">
  <?php if (progresso_ativo()): ?>
    <?= (int) $totalFeitas ?> de <?= (int) $totalAulas ?> aulas concluídas.
  <?php else: ?>
    <?= (int) $totalAulas ?> aulas publicadas.
  <?php endif; ?>
</p>

<?php if ($continuar !== null): ?>
<section class="cartao cartao--destaque continuar" aria-labelledby="t-continuar">
  <h2 id="t-continuar" class="continuar__rotulo"><?= $statusContinuar === 'andamento' ? 'Continuar de onde parou' : 'Próxima aula' ?></h2>
  <p class="continuar__titulo"><span class="marca-texto"><?= h($continuar['titulo']) ?></span></p>
  <p class="continuar__meta"><?= h($continuar['area_nome']) ?> · <?= h($continuar['assunto_nome']) ?> · <?= h(minutos_rotulo($continuar['duracao_min'] === null ? null : (int) $continuar['duracao_min'])) ?></p>
  <p><a class="btn btn--grande" href="<?= h(u('aula.php?id=' . (int) $continuar['id'])) ?>"><?= $statusContinuar === 'andamento' ? 'Retomar aula' : 'Abrir aula' ?></a></p>
</section>
<?php else: ?>
<div class="aviso"><p><strong>Nenhuma aula para continuar.</strong> Todas as aulas publicadas já foram concluídas, ou ainda não há aulas.</p></div>
<?php endif; ?>

<section aria-labelledby="t-areas" class="bloco">
  <h2 id="t-areas">Progresso por área</h2>
  <div class="grade-areas">
    <?php foreach ($areas as $a):
        $p = $prog[(int) $a['id']] ?? ['total' => 0, 'feitas' => 0];
        $pct = $p['total'] > 0 ? (int) round($p['feitas'] / $p['total'] * 100) : 0; ?>
      <article class="cartao area-prog">
        <div class="area-prog__topo">
          <h3><a href="<?= h(u('biblioteca.php?area=' . rawurlencode($a['slug']))) ?>"><?= h($a['nome']) ?></a></h3>
          <?php if (progresso_ativo()): ?><p class="num-grande"><?= $pct ?>%</p><?php endif; ?>
        </div>
        <?php if (progresso_ativo()): ?>
          <progress max="100" value="<?= $pct ?>" aria-label="<?= h($a['nome']) ?>: <?= $pct ?>% concluído"><?= $pct ?>%</progress>
          <p class="meta"><?= (int) $p['feitas'] ?> de <?= (int) $p['total'] ?> aulas</p>
        <?php else: ?>
          <p class="meta"><?= (int) $p['total'] ?> aulas</p>
        <?php endif; ?>
      </article>
    <?php endforeach; ?>
  </div>
</section>

<?php if (aluno_unico()): ?>
<section aria-labelledby="t-plano" class="bloco">
  <h2 id="t-plano">Plano de estudo (app de questões)</h2>
  <p class="meta">Este é o plano <strong>gravado</strong> pelo app (feito ao encerrar um provão ou ao clicar em "Gravar e recalcular", sempre a partir do dia seguinte). A aba Plano do app calcula um plano novo a partir de hoje, por isso os dias podem aparecer deslocados até você gravá-lo.</p>
  <?php if (app_db() === null): ?>
    <div class="aviso"><p>O plano e os provões vêm do app de questões. Ele ainda não foi encontrado neste computador.
      <?php if ($linkApp !== ''): ?>Abra o app em <a href="<?= h($linkApp) ?>" rel="noopener"><?= h($linkApp) ?></a> e gere o plano lá.<?php endif; ?></p></div>
  <?php elseif ($plano === []): ?>
    <div class="aviso"><p>Não há atividades planejadas para os próximos dias.
      <?php if ($linkApp !== ''): ?>Gere o plano na aba Plano do <a href="<?= h($linkApp) ?>" rel="noopener">app de questões</a>.<?php endif; ?></p></div>
  <?php else: ?>
    <?php if (array_key_first($plano) > date('Y-m-d')): ?>
      <p class="meta">Não há atividades planejadas para hoje: o plano do app começa em <?= h(data_br((string) array_key_first($plano))) ?>.</p>
    <?php endif; ?>
    <div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-plano">
      <table class="tabela tabela--cartoes">
        <caption class="so-leitor">Atividades planejadas para os próximos dias</caption>
        <thead>
          <tr><th scope="col">Dia</th><th scope="col">Atividade</th><th scope="col" class="num">Duração</th><th scope="col">Status</th></tr>
        </thead>
        <tbody>
          <?php foreach ($plano as $data => $dia):
              $linhas = $dia['itens'];
              if ($dia['revisao'] > 0) {
                  array_unshift($linhas, ['codigo' => '', 'descricao' => 'Revisão do caderno de erros: ' . questoes_rotulo((int) $dia['revisao']), 'tipo' => 'revisao',
                                          'quantidade' => $dia['revisao'], 'minutos' => 0, 'feito' => false]);
              }
              foreach ($linhas as $it): [$rot, $cls] = status_rotulo($it['feito'] ? 'concluida' : 'nova'); ?>
            <tr>
              <th scope="row" data-label="Dia"><?= h(dia_semana_br($data)) ?></th>
              <td data-label="Atividade">
                <?php if ($it['codigo'] !== ''): ?><strong><?= h($it['codigo']) ?></strong> · <?= h(tipo_plano_rotulo($it['tipo'])) ?>, <?= h(questoes_rotulo((int) $it['quantidade'])) ?><?php else: ?><?= h($it['descricao']) ?><?php endif; ?>
              </td>
              <td data-label="Duração" class="num"><?= $it['minutos'] > 0 ? (int) $it['minutos'] . ' min' : '—' ?></td>
              <td data-label="Status"><span class="chip <?= h($cls) ?>"><?= h($rot) ?></span></td>
            </tr>
          <?php endforeach; endforeach; ?>
        </tbody>
      </table>
    </div>
  <?php endif; ?>
</section>
<?php endif; ?>

<?php if (app_db() !== null): ?>
<section aria-labelledby="t-sim" class="bloco" id="simulados">
  <h2 id="t-sim">Provões e prática (Matemática)</h2>
  <?php if ($pratica !== null): ?>
    <p class="meta">Questões respondidas (prática e provões; as em branco não contam): <?= (int) $pratica['total'] ?> · últimos 7 dias: <?= (int) $pratica['acertos_semana'] ?> acertos em <?= (int) $pratica['semana'] ?> ·
      habilidades praticadas: <?= (int) $pratica['habilidades_praticadas'] ?></p>
  <?php endif; ?>
  <?php if ($provoes === []): ?>
    <div class="aviso"><p>Nenhum provão concluído ainda.</p></div>
  <?php else: ?>
    <div class="tabela-wrap" tabindex="0" role="region" aria-labelledby="t-sim">
      <table class="tabela tabela--cartoes">
        <caption class="so-leitor">Últimos provões de Matemática</caption>
        <thead>
          <tr><th scope="col">Data</th><th scope="col">Tipo</th><th scope="col" class="num">Acertos</th><th scope="col" class="num">Aproveitamento</th></tr>
        </thead>
        <tbody>
          <?php foreach ($provoes as $pv): ?>
            <tr>
              <th scope="row" data-label="Data"><?= h(data_br($pv['data'])) ?></th>
              <td data-label="Tipo"><?= h(modo_provao_rotulo($pv['modo'])) ?><?= $pv['ano'] !== null ? ' · ' . (int) $pv['ano'] : '' ?></td>
              <td data-label="Acertos" class="num"><?= (int) $pv['acertos'] ?> de <?= (int) $pv['questoes'] ?><?= $pv['em_branco'] > 0 ? ' (' . (int) $pv['em_branco'] . ' em branco)' : '' ?></td>
              <td data-label="Aproveitamento" class="num"><?= h(number_format($pv['nota_pct'], 0, ',', '.')) ?>%</td>
            </tr>
          <?php endforeach; ?>
        </tbody>
      </table>
    </div>
    <p class="meta">Aproveitamento é a porcentagem de acertos, não uma nota TRI.</p>
  <?php endif; ?>
</section>
<?php endif; ?>
<?php fechar_app();
