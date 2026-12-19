<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/calendario.php';

$hoje = date('Y-m-d');
$diaSel = data_valida(isset($_GET['dia']) && is_string($_GET['dia']) ? $_GET['dia'] : null);
$mesIni = mes_valido(isset($_GET['mes']) && is_string($_GET['mes']) ? $_GET['mes'] : null)
    ?? ($diaSel !== null ? substr($diaSel, 0, 8) . '01' : date('Y-m-01'));
$tMes = strtotime($mesIni . ' 12:00:00');
$mesAnt = date('Y-m', strtotime('-1 month', $tMes));
$mesProx = date('Y-m', strtotime('+1 month', $tMes));
$diasNoMes = (int) date('t', $tMes);
$mesFim = date('Y-m-', $tMes) . sprintf('%02d', $diasNoMes);

// A grade começa no domingo da primeira semana e termina no sábado da última (como no Google Agenda).
$gradeIni = date('Y-m-d', strtotime($mesIni . ' -' . (int) date('w', strtotime($mesIni . ' 12:00:00')) . ' days'));
$gradeFim = date('Y-m-d', strtotime($mesFim . ' +' . (6 - (int) date('w', strtotime($mesFim . ' 12:00:00'))) . ' days'));
$eventos = eventos_do_periodo($gradeIni, $gradeFim);

if ($diaSel === null) {
    $diaSel = ($hoje >= $mesIni && $hoje <= $mesFim) ? $hoje : $mesIni;
}
$eventosDia = $eventos[$diaSel] ?? [];
if (!isset($eventos[$diaSel])) {
    $eventosDia = eventos_do_periodo($diaSel, $diaSel)[$diaSel] ?? [];   // dia de outro mês
}
$resumoDia = resumo_para_agenda($diaSel, $eventosDia);
$tituloMes = ucfirst(MESES_PT[(int) date('n', $tMes)]) . ' de ' . date('Y', $tMes);

function link_cal(string $mes, ?string $dia = null): string
{
    return h(u('calendario.php') . '?mes=' . $mes . ($dia !== null ? '&dia=' . $dia : '') . ($dia !== null ? '#dia-detalhe' : ''));
}

abrir_app('Calendário', 'calendario');
?>
<div class="cabecalho-pagina">
  <h1>Calendário</h1>
  <?php if (plano_exportavel(date('Y-m-d'), date('Y-m-d', strtotime('+365 days')))): ?>
  <p class="cal__acoes">
    <a class="btn btn--secundario" href="<?= h(u('calendario-ics.php')) ?>" download>Baixar plano de estudo (.ics)</a>
  </p>
  <?php endif; ?>
</div>
<?php if (aluno_unico()): ?>
<p class="meta">Mostra o plano gravado no app de questões, as aulas que você concluiu e os provões. O arquivo .ics serve para o Google Agenda, o Outlook e o calendário do celular.</p>
<?php else: ?>
<p class="meta">Mostra as aulas que você concluiu, dia a dia, e o seu <a href="<?= h(u('cronograma.php')) ?>">cronograma até o Enem</a>, quando você gerar um.</p>
<?php endif; ?>
<?php if (aluno_unico() && app_db() === null): ?>
  <div class="aviso" role="status"><p>O banco do app de questões não foi encontrado, então o plano de estudo e os provões não aparecem. As aulas concluídas continuam aqui.</p></div>
<?php endif; ?>

<nav class="cal__nav" aria-label="Mês do calendário">
  <a class="btn btn--sutil" href="<?= link_cal($mesAnt) ?>" aria-label="Mês anterior"><span aria-hidden="true">‹</span> <?= h(MESES_PT[(int) date('n', strtotime($mesAnt . '-01'))]) ?></a>
  <h2 class="cal__mes" id="t-cal"><?= h($tituloMes) ?></h2>
  <a class="btn btn--sutil" href="<?= link_cal(date('Y-m')) ?>">Hoje</a>
  <a class="btn btn--sutil" href="<?= link_cal($mesProx) ?>" aria-label="Próximo mês"><?= h(MESES_PT[(int) date('n', strtotime($mesProx . '-01'))]) ?> <span aria-hidden="true">›</span></a>
</nav>

<ul class="cal__legenda" aria-label="Legenda">
  <li><span class="cal__ev cal__ev--plano">Plano</span> atividade do plano de estudo</li>
  <li><span class="cal__ev cal__ev--revisao">Revisão</span> caderno de erros</li>
  <li><span class="cal__ev cal__ev--aula">Aula</span> aula concluída</li>
  <li><span class="cal__ev cal__ev--provao">Provão</span> provão feito</li>
  <li><span class="cal__ev cal__ev--cron">Cronograma</span> atividade do seu <a href="<?= h(u('cronograma.php')) ?>">cronograma até o Enem</a></li>
</ul>

<div class="cal" role="region" aria-labelledby="t-cal">
  <table class="cal__grade">
    <caption class="so-leitor">Calendário de <?= h($tituloMes) ?>. Cada dia é um link que abre os detalhes abaixo da grade.</caption>
    <thead>
      <tr>
        <?php foreach (DIAS_SEMANA_CURTO as $i => $d): ?>
          <th scope="col"><abbr title="<?= h(DIAS_SEMANA_PT[$i]) ?>"><?= h($d) ?></abbr></th>
        <?php endforeach; ?>
      </tr>
    </thead>
    <tbody>
      <?php
      $dia = $gradeIni;
      while ($dia <= $gradeFim):
          echo '<tr>';
          for ($c = 0; $c < 7; $c++, $dia = date('Y-m-d', strtotime($dia . ' +1 day'))):
              $evs = $eventos[$dia] ?? [];
              $fora = substr($dia, 0, 7) !== substr($mesIni, 0, 7);
              $classes = 'cal__dia' . ($fora ? ' cal__dia--fora' : '') . ($dia === $hoje ? ' cal__dia--hoje' : '') . ($dia === $diaSel ? ' cal__dia--sel' : '');
              $n = (int) substr($dia, 8, 2);
              $rotulo = $n . ' de ' . MESES_PT[(int) substr($dia, 5, 2)] . ($dia === $hoje ? ', hoje' : '') . ', ' . (count($evs) === 0 ? 'sem eventos' : count($evs) . (count($evs) === 1 ? ' evento' : ' eventos'));
              ?>
        <td class="<?= $classes ?>"<?= $dia === $hoje ? ' aria-current="date"' : '' ?>>
          <a class="cal__link" href="<?= link_cal(substr($dia, 0, 7), $dia) ?>" aria-label="<?= h($rotulo) ?>"<?= $dia === $diaSel ? ' aria-current="true"' : '' ?>>
            <span class="cal__num"><?= $n ?></span>
            <?php foreach (array_slice($evs, 0, 3) as $e): ?>
              <span class="cal__ev cal__ev--<?= h($e['tipo']) ?><?= $e['feito'] ? ' cal__ev--feito' : '' ?>"><?= h($e['rotulo']) ?></span>
            <?php endforeach; ?>
            <?php if (count($evs) > 3): ?><span class="cal__mais">+<?= count($evs) - 3 ?> mais</span><?php endif; ?>
            <?php if ($evs !== []): ?><span class="cal__contagem" aria-hidden="true"><?= count($evs) ?></span><?php endif; ?>
          </a>
        </td>
          <?php endfor;
          echo '</tr>';
      endwhile; ?>
    </tbody>
  </table>
</div>

<section class="bloco cal__detalhe" id="dia-detalhe" aria-labelledby="t-dia" tabindex="-1">
  <h2 id="t-dia"><?= h(ucfirst(data_extenso($diaSel))) ?><?= $diaSel === $hoje ? ' (hoje)' : '' ?></h2>
  <?php if ($eventosDia === []): ?>
    <div class="aviso" role="status"><p>Nada neste dia.<?= $diaSel >= $hoje ? ' O plano de estudo do app cobre alguns dias à frente; gere ou grave o plano na aba Plano do app para preenchê-lo.' : '' ?></p></div>
  <?php else: ?>
    <ul class="cal__lista">
      <?php foreach ($eventosDia as $e): ?>
        <li class="cartao cal__item">
          <span class="cal__ev cal__ev--<?= h($e['tipo']) ?>"><?= h(tipo_evento_rotulo($e['tipo'])) ?></span>
          <div>
            <p class="cal__titulo"><?= $e['link'] ? '<a href="' . h($e['link']) . '">' . h($e['rotulo']) . '</a>' : h($e['rotulo']) ?></p>
            <p class="meta"><?= h($e['detalhe']) ?><?= $e['minutos'] ? ' · ' . (int) $e['minutos'] . ' min' : '' ?><?= $e['feito'] && $e['tipo'] === 'plano' ? ' · feito' : '' ?></p>
            <?php if (!empty($e['descricao'])): ?><p class="meta"><?= h($e['descricao']) ?></p><?php endif; ?>
          </div>
        </li>
      <?php endforeach; ?>
    </ul>
  <?php endif; ?>

  <?php if ($resumoDia !== null): ?>
    <p class="cal__acoes">
      <a class="btn" href="<?= h(google_agenda_url($resumoDia)) ?>" target="_blank" rel="noopener noreferrer">Adicionar ao Google Agenda<span class="so-leitor"> (abre em nova aba)</span></a>
      <a class="btn btn--secundario" href="<?= h(u('calendario-ics.php?dia=' . $diaSel)) ?>" download>Baixar este dia (.ics)</a>
    </p>
    <p class="meta">O botão do Google abre o Google Agenda com o evento já preenchido (dia inteiro): o texto do plano só é enviado ao Google se você clicar nele e salvar.</p>
  <?php endif; ?>
</section>
<?php fechar_app();
