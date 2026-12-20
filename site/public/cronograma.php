<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/calendario.php';

/** Cronograma de estudo até o Enem (D40): o aluno escolhe as datas e o tempo, a IA ajusta as prioridades, o código monta os dias. */
if (!ia_configurada()) {
    http_response_code(404);
    abrir_app('Cronograma', 'calendario');
    echo '<h1>Cronograma</h1><p>O cronograma por IA não está ligado neste site.</p>';
    fechar_app();
    exit;
}
iniciar_sessao(true);
$uid = ia_usuario_id();
if ($uid === null) {
    flash('erro', 'Entre na sua conta para montar o seu cronograma.');
    redirecionar('entrar.php');
}
$erro = '';
$hoje = date('Y-m-d');
$v = ['inicio' => $hoje, 'fim' => cron_data_enem_padrao(), 'dias' => [1, 2, 3, 4, 5, 6], 'minutos' => 90, 'objetivo' => ''];

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    $acao = (string) ($_POST['acao'] ?? '');
    if ($acao === 'apagar') {
        flash('ok', cron_apagar($uid) ? 'Cronograma apagado.' : 'Você não tinha cronograma.');
        redirecionar('cronograma.php');
    }
    if ($acao === 'gerar') {
        $v['inicio'] = data_valida_cron((string) ($_POST['inicio'] ?? '')) ?? '';
        $v['fim'] = data_valida_cron((string) ($_POST['fim'] ?? '')) ?? '';
        $v['dias'] = array_values(array_unique(array_filter(array_map('intval', (array) ($_POST['dias'] ?? [])), static fn ($d) => $d >= 1 && $d <= 7)));
        $v['minutos'] = (int) ($_POST['minutos'] ?? 0);
        $v['objetivo'] = mb_substr(trim((string) preg_replace('/\s+/u', ' ', (string) ($_POST['objetivo'] ?? ''))), 0, 300);
        if ($v['inicio'] === '' || $v['fim'] === '') {
            $erro = 'Informe as duas datas.';
        } elseif (!ia_dentro_do_limite($uid)) {
            http_response_code(429);
            $erro = 'Você fez muitos pedidos em pouco tempo. Aguarde alguns minutos.';
        } else {
            if (!empty($_POST['aceito']) && !ia_consentiu()) {
                ia_consentir(true);
            }
            for ($i = 0; $i < 3; $i++) {          // gerar um cronograma pesa mais que uma pergunta
                ia_registrar_uso($uid);
            }
            $consentiu = ia_consentiu();
            $chaveDoAluno = $consentiu ? ia_chave_do_aluno() : null;
            $objetivoEnviado = $v['objetivo'];
            $semIaHoje = false;
            if ($objetivoEnviado !== '' && $consentiu && $chaveDoAluno === null && ia_restantes_hoje($uid, false) === 0) {
                $objetivoEnviado = '';                  // limite diário de IA atingido: o cronograma sai com as prioridades padrão
                $semIaHoje = true;
            }
            $r = ia_chamar('/ai/cronograma', [
                'inicio' => $v['inicio'], 'fim' => $v['fim'], 'dias_semana' => $v['dias'], 'minutos' => $v['minutos'], 'objetivo' => $objetivoEnviado,
                'concluidos' => cron_assuntos_concluidos($uid), 'consentimento' => $consentiu,
            ], $chaveDoAluno);
            $d = $r['dados'];
            if ($r['status'] === 422 || ($d !== null && ($d['tipo'] ?? '') === 'erro')) {
                $erro = is_string($d['erro'] ?? null) ? (string) $d['erro'] : 'Confira as datas, os dias da semana e o tempo por dia.';
            } elseif ($r['status'] !== 200 || $d === null) {
                $erro = 'O gerador de cronograma está indisponível agora. Tente de novo em instantes.';
            } elseif (($d['tipo'] ?? '') === 'bloqueada') {
                error_log('[tutor-enem] ia: objetivo do cronograma bloqueado pelos guardrails (usuario ' . $uid . ')');
                for ($i = 0; $i < 4; $i++) {
                    ia_registrar_uso($uid);
                }
                $erro = is_string($d['resposta'] ?? null) ? (string) $d['resposta'] : 'Não posso seguir esse tipo de pedido.';
            } elseif (($plano = cron_validar($d)) === null) {
                error_log('[tutor-enem] cronograma: resposta do serviço fora do formato');
                $erro = 'Não consegui montar o cronograma agora. Tente de novo.';
            } else {
                cron_salvar($uid, $v['inicio'], $v['fim'], ['dias_semana' => $v['dias'], 'minutos' => $v['minutos'], 'objetivo_enviado' => $objetivoEnviado !== ''], $plano);
                if ($plano['origem'] === 'ia' && $chaveDoAluno === null && ia_limite_diario_vale($uid, false)) {
                    ia_registrar_uso_diario($uid);
                }
                flash('ok', 'Cronograma pronto. Ele também aparece no seu calendário.');
                if ($semIaHoje) {
                    flash('erro', 'O seu objetivo não foi enviado à IA porque você chegou ao limite diário de respostas com IA; o cronograma usa as prioridades padrão. Gere de novo amanhã para a IA ajustar.');
                }
                redirecionar('cronograma.php');
            }
        }
    }
}

$plano = cron_atual($uid);
$feitos = array_flip(cron_assuntos_concluidos($uid));
$aulas = cron_aula_por_assunto();
$consentiu = ia_consentiu();
$nomesDias = [1 => 'Segunda', 2 => 'Terça', 3 => 'Quarta', 4 => 'Quinta', 5 => 'Sexta', 6 => 'Sábado', 7 => 'Domingo'];

abrir_app('Cronograma até o Enem', 'cronograma');
echo flash_html();
?>
<div class="cabecalho-pagina">
  <h1>Cronograma até o Enem</h1>
  <?php if ($plano !== null): ?>
  <p class="cal__acoes">
    <a class="btn btn--secundario" href="<?= h(u('calendario-ics.php')) ?>" download>Baixar para a agenda (.ics)</a>
    <a class="btn btn--sutil" href="<?= h(u('calendario.php') . '?mes=' . substr($hoje < $plano['inicio'] ? $plano['inicio'] : $hoje, 0, 7)) ?>">Ver no calendário</a>
  </p>
  <?php endif; ?>
</div>
<p class="meta">Escolha desde quando você quer estudar e o dia da prova. O sistema distribui os assuntos do site pelos dias, com revisões, simulados e dois provões completos. Se você contar o seu objetivo, a IA ajusta as prioridades.</p>

<?php if ($erro !== ''): ?><div class="aviso aviso--erro" role="alert"><p><?= h($erro) ?></p></div><?php endif; ?>

<section class="cartao bloco" aria-labelledby="t-form">
  <h2 id="t-form"><?= $plano === null ? 'Montar o cronograma' : 'Montar de novo (substitui o atual)' ?></h2>
  <form method="post" action="" class="form-aula cron__form" id="cron-form">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="gerar">
    <div class="cron__linha">
      <div class="campo"><label for="c-inicio">Começar em</label>
        <input id="c-inicio" name="inicio" type="date" required value="<?= h($v['inicio']) ?>"></div>
      <div class="campo"><label for="c-fim">Dia do Enem (primeiro dia de prova)</label>
        <input id="c-fim" name="fim" type="date" required value="<?= h($v['fim']) ?>" aria-describedby="d-fim">
        <p class="campo__dica" id="d-fim">Data estimada (primeiro domingo de novembro). Troque pela data oficial quando o Inep publicar o edital.</p></div>
    </div>
    <fieldset class="campo"><legend>Dias da semana em que você estuda</legend>
      <?php foreach ($nomesDias as $n => $nome): ?>
        <label class="cron__dia"><input type="checkbox" name="dias[]" value="<?= $n ?>" <?= in_array($n, $v['dias'], true) ? 'checked' : '' ?>> <?= h($nome) ?></label>
      <?php endforeach; ?>
    </fieldset>
    <div class="campo"><label for="c-min">Tempo por dia de estudo</label>
      <select id="c-min" name="minutos">
        <?php foreach ([30 => '30 minutos', 45 => '45 minutos', 60 => '1 hora', 90 => '1 hora e meia', 120 => '2 horas', 180 => '3 horas', 240 => '4 horas'] as $m => $rot): ?>
          <option value="<?= $m ?>" <?= $v['minutos'] === $m ? 'selected' : '' ?>><?= h($rot) ?></option>
        <?php endforeach; ?>
      </select></div>
    <div class="campo"><label for="c-obj">Seu objetivo e suas dificuldades (opcional)</label>
      <textarea id="c-obj" name="objetivo" rows="3" maxlength="300" aria-describedby="d-obj" placeholder="Ex.: quero medicina; tenho dificuldade em Matemática e em redação"><?= h($v['objetivo']) ?></textarea>
      <p class="campo__dica" id="d-obj">Até 300 caracteres. Não escreva dados pessoais. Sem objetivo, o cronograma usa prioridades iguais e a IA não é chamada.</p></div>
    <?php if (!$consentiu): ?>
      <div class="campo"><label class="cron__dia"><input type="checkbox" name="aceito" value="1"> Aceito enviar o meu objetivo a um provedor de inteligência artificial, que pode ficar em outro país, para ajustar as prioridades. <a href="<?= h(u('privacidade.php')) ?>">Como tratamos isso</a>.</label></div>
    <?php endif; ?>
    <button type="submit" class="btn" id="cron-gerar">Gerar cronograma</button>
    <p class="meta" id="cron-espera" role="status" hidden>Montando o seu cronograma… pode levar alguns segundos.</p>
  </form>
</section>

<?php if ($plano !== null): ?>
<?php
    $est = $plano['estatisticas'];
    $porMes = [];
    foreach ($plano['dias'] as $d) {
        $porMes[substr($d['data'], 0, 7)][] = $d;
    }
    $mesAtual = substr($hoje, 0, 7);
?>
<section class="cartao bloco" aria-labelledby="t-plano">
  <h2 id="t-plano">Seu cronograma: <?= h(date('d/m/Y', strtotime($plano['inicio']))) ?> a <?= h(date('d/m/Y', strtotime($plano['fim']))) ?></h2>
  <p class="meta cron__rotulo"><?= h((string) $plano['rotulo']) ?> Para dúvidas aprofundadas, procure um professor.</p>
  <?php if ($plano['resumo'] !== ''): ?><p><?= h((string) $plano['resumo']) ?></p><?php endif; ?>
  <?php foreach ($plano['avisos'] as $a): ?><div class="aviso" role="status"><p><?= h((string) $a) ?></p></div><?php endforeach; ?>
  <ul class="cron__numeros">
    <li><strong><?= (int) ($est['dias_de_estudo'] ?? 0) ?></strong> dias de estudo</li>
    <li><strong><?= (int) ($est['assuntos_no_conteudo'] ?? 0) ?></strong> assuntos novos</li>
    <li><strong><?= (int) ($est['simulados'] ?? 0) ?></strong> simulados</li>
    <li><strong><?= (int) ($est['provoes'] ?? 0) ?></strong> provões completos</li>
    <li><strong><?= h((string) round((float) ($est['horas'] ?? 0))) ?></strong> horas no total</li>
  </ul>
  <?php if ($plano['dicas'] !== []): ?>
    <h3>Dicas</h3>
    <ul class="pts"><?php foreach ($plano['dicas'] as $dica): ?><li><?= h((string) $dica) ?></li><?php endforeach; ?></ul>
  <?php endif; ?>
  <p class="meta">Os simulados e os provões usam provas anteriores do Inep (gratuitas no site do Inep), no tempo da prova: 5 h 30 no 1º dia e 5 h no 2º, como no edital do Enem 2023.</p>

  <?php foreach ($porMes as $mes => $dias): ?>
    <details class="cron__mes" <?= $mes === $mesAtual || ($mes === substr($plano['inicio'], 0, 7) && $mesAtual < $mes) ? 'open' : '' ?>>
      <summary><?= h(ucfirst(MESES_PT[(int) substr($mes, 5, 2)]) . ' de ' . substr($mes, 0, 4)) ?> <span class="meta">(<?= count($dias) ?> dias)</span></summary>
      <ol class="cron__dias">
        <?php foreach ($dias as $d): $t = strtotime($d['data'] . ' 12:00:00'); ?>
          <li class="cron__dia-item<?= $d['data'] === $hoje ? ' cron__dia-item--hoje' : '' ?>">
            <p class="cron__data"><a href="<?= h(u('calendario.php') . '?mes=' . substr($d['data'], 0, 7) . '&dia=' . $d['data'] . '#dia-detalhe') ?>"><?= h(DIAS_SEMANA_CURTO[(int) date('w', $t)] . ', ' . date('d/m', $t)) ?></a>
              <span class="chip"><?= h(CRON_FASE_ROTULO[$d['fase']] ?? '') ?></span><?= $d['data'] === $hoje ? ' <span class="chip chip--ok">hoje</span>' : '' ?></p>
            <ul>
              <?php foreach ($d['itens'] as $i): $slug = $i['assunto']; ?>
                <li><span class="cal__ev cal__ev--cron cron__tipo"><?= h(CRON_TIPO_ROTULO[$i['tipo']] ?? '') ?></span>
                  <?php if ($slug !== '' && isset($aulas[$slug]) && $i['tipo'] === 'aula'): ?>
                    <a href="<?= h(u('aula.php?id=' . (int) $aulas[$slug])) ?>"><?= h($i['titulo']) ?></a>
                  <?php else: ?><?= h($i['titulo']) ?><?php endif; ?>
                  <?= $i['minutos'] > 0 ? '<span class="meta">· ' . (int) $i['minutos'] . ' min</span>' : '' ?>
                  <?= $i['tipo'] === 'aula' && isset($feitos[$slug]) ? '<span class="chip chip--ok">assunto concluído</span>' : '' ?>
                  <?php if ($i['detalhe'] !== ''): ?><br><span class="meta"><?= h($i['detalhe']) ?></span><?php endif; ?></li>
              <?php endforeach; ?>
            </ul>
          </li>
        <?php endforeach; ?>
      </ol>
    </details>
  <?php endforeach; ?>

  <form method="post" action="" class="form-aula">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="apagar">
    <button type="submit" class="btn btn--sutil">Apagar o cronograma</button>
  </form>
</section>
<?php endif; ?>
<script src="<?= h(asset('assets/js/cronograma.js')) ?>" defer></script>
<?php fechar_app();
