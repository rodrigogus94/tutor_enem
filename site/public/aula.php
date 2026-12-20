<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

$id = parametro_id('id');
$ehAdmin = eh_admin();
$aula = $id > 0 ? obter_aula($id, !$ehAdmin) : null;   // alunos só veem aulas publicadas; o admin também vê rascunhos
if ($aula === null) {
    http_response_code(404);
    abrir_app('Aula não encontrada', 'biblioteca');
    echo '<h1>Aula não encontrada</h1><p><a class="btn" href="' . h(u('biblioteca.php')) . '">Voltar para a biblioteca</a></p>';
    fechar_app();
    exit;
}
if (aluno_unico() || ia_configurada()) {
    iniciar_sessao(true);   // o botão "Marcar como concluída" e o chat de dúvidas precisam do token CSRF
}
$proxima = proxima_aula($aula);
$irmas = aulas_da_area((int) $aula['area_id'], true);
$paragrafos = array_filter(array_map('trim', preg_split('/\R{2,}/', (string) ($aula['resumo'] ?? '')) ?: []));
$habilidades = habilidades_do_assunto((int) $aula['assunto_id']);
$competencias = competencias_redacao_do_assunto((int) $aula['assunto_id']);
$status = status_aula((int) $aula['id']);
[$rotStatus, $clsStatus] = status_rotulo($status);
$statusMapa = status_das_aulas();
$fonteMatriz = metadado('matriz_documento');
$enderecoMatriz = metadado('matriz_endereco');
$licencaMatriz = metadado('matriz_licenca');
$praticaUrl = null;                       // prática de questões do assunto (só com o app local ligado)
$chavesHab = chaves_do_assunto((string) $aula['area_slug'], (string) $aula['assunto_slug'], (int) $aula['assunto_id']);
if (questoes_disponiveis() && $chavesHab !== [] && (int) $aula['publicada'] === 1 && questoes_das_habilidades($chavesHab) !== 0) {
    $praticaUrl = questoes_url(['habilidades' => $chavesHab, 'n' => 5, 'titulo' => $aula['assunto_nome'],
        'voltar' => u('aula.php?id=' . (int) $aula['id']), 'proxima' => $proxima !== null ? u('aula.php?id=' . (int) $proxima['id']) : null]);
}

abrir_app($aula['titulo'], 'aula');
echo flash_html();
?>
<?php if ((int) $aula['publicada'] === 0): ?>
  <div class="aviso aviso--atencao" role="status"><p><strong>Rascunho.</strong> Só administradores veem esta aula. Para publicar, marque "Publicada" na edição.
    <a href="<?= h(u('admin/aula-form.php?id=' . (int) $aula['id'])) ?>">Editar a aula</a></p></div>
<?php endif; ?>
<nav aria-label="Você está em" class="migalhas">
  <ol>
    <li><a href="<?= h(u('biblioteca.php')) ?>">Biblioteca</a></li>
    <li><a href="<?= h(u('biblioteca.php?area=' . rawurlencode($aula['area_slug']))) ?>"><?= h($aula['area_nome']) ?></a></li>
    <li><a href="<?= h(u('biblioteca.php?assunto=' . (int) $aula['assunto_id'])) ?>"><?= h($aula['assunto_nome']) ?></a></li>
    <li aria-current="page"><?= h($aula['titulo']) ?></li>
  </ol>
</nav>

<div class="aula">
  <article class="aula__principal">
    <h1><span class="marca-texto"><?= h($aula['titulo']) ?></span></h1>
    <p class="subtitulo"><?= h($aula['area_nome']) ?> · <?= h($aula['assunto_nome']) ?> · <?= h(minutos_rotulo($aula['duracao_min'] === null ? null : (int) $aula['duracao_min'])) ?>
      <?php if (progresso_ativo()): ?><span class="chip <?= h($clsStatus) ?>"><?= h($rotStatus) ?></span><?php endif; ?></p>

    <a class="pular pular--local" href="#acoes-aula">Pular o vídeo e ir para as ações da aula</a>
    <?= youtube_player_html($aula['youtube_id'], 'Aula: ' . $aula['titulo'], (int) $aula['inicio_seg']) ?>

    <p class="meta credito">
      Vídeo de <strong><?= h($aula['canal'] ?? 'canal não informado') ?></strong> no YouTube<?= $aula['titulo_video'] ? ' · título original: “' . h($aula['titulo_video']) . '”' : '' ?>.
      <?php if ($ehAdmin): ?>        <?php /* o estado da revisão é do administrador; o aluno não vê */ ?>
        <?php if ((int) $aula['revisada'] === 1): ?>
          <span class="chip chip--ok">Revisada</span>
        <?php else: ?>
          <span class="chip chip--aviso">Vídeo sugerido, ainda não revisado</span>
        <?php endif; ?>
      <?php endif; ?>
    </p>

    <div class="aula__acoes" id="acoes-aula" tabindex="-1">
      <?php if (progresso_ativo() && (int) $aula['publicada'] === 1): ?>
        <form method="post" action="<?= h(u('progresso.php')) ?>" class="aula__form">
          <?= csrf_campo() ?>
          <input type="hidden" name="aula_id" value="<?= (int) $aula['id'] ?>">
          <?php if ($status === 'concluida'): ?>
            <button type="submit" name="status" value="nova" class="btn btn--secundario">Desmarcar conclusão</button>
          <?php else: ?>
            <button type="submit" name="status" value="concluida" class="btn">Marcar como concluída</button>
            <?php if ($status === 'nova'): ?>
              <button type="submit" name="status" value="andamento" class="btn btn--sutil">Estou assistindo</button>
            <?php else: ?>
              <button type="submit" name="status" value="nova" class="btn btn--sutil">Voltar para "Nova"</button>
            <?php endif; ?>
          <?php endif; ?>
        </form>
      <?php endif; ?>
      <?php if ($proxima !== null): ?>
        <a class="btn btn--secundario" href="<?= h(u('aula.php?id=' . (int) $proxima['id'])) ?>">Próxima aula<span class="so-leitor">: <?= h($proxima['titulo']) ?></span></a>
      <?php endif; ?>
    </div>
    <?php if ($proxima === null): ?><p class="meta">Esta é a última aula desta área.</p><?php endif; ?>

    <?php if ($praticaUrl !== null): ?>
    <section class="aula__fixar" aria-labelledby="t-fixar">
      <h2 id="t-fixar">E agora?</h2>
      <p>Quer fixar <strong><?= h($aula['assunto_nome']) ?></strong> antes de seguir? Responda 5 questões do Enem sobre este assunto ou continue assistindo.</p>
      <div class="aula__fixar-acoes">
        <a class="btn" href="<?= h($praticaUrl) ?>" rel="noopener">Responder 5 questões sobre este assunto</a>
        <?php if ($proxima !== null): ?>
          <a class="btn btn--secundario" href="<?= h(u('aula.php?id=' . (int) $proxima['id'])) ?>">Continuar assistindo<span class="so-leitor">: <?= h($proxima['titulo']) ?></span></a>
        <?php endif; ?>
      </div>
      <p class="meta">As questões abrem no app de questões e ele traz você de volta a esta aula. <a href="<?= h(u('questoes.php')) ?>">Escolher outras áreas ou assuntos</a>.</p>
    </section>
    <?php endif; ?>
  </article>

  <aside class="aula__lista" aria-labelledby="t-lista">
    <h2 id="t-lista" class="aula__lista-titulo">Aulas de <?= h($aula['area_nome']) ?></h2>
    <?php $grupo = null; foreach ($irmas as $a):
        if ($grupo !== (int) $a['assunto_id']) {
            if ($grupo !== null) { echo '</ol>'; }
            $grupo = (int) $a['assunto_id'];
            echo '<h3 class="aula__assunto">' . h($a['assunto_nome']) . '</h3><ol>';
        }
        [$rot, $cls] = status_rotulo($statusMapa[$a['id']] ?? 'nova');
        $eh = (int) $a['id'] === (int) $aula['id']; ?>
        <li>
          <a href="<?= h(u('aula.php?id=' . (int) $a['id'])) ?>" class="aula__item" <?= $eh ? 'aria-current="page"' : '' ?>>
            <span><?= h($a['titulo']) ?></span>
            <?php if (progresso_ativo()): ?><span class="chip <?= h($cls) ?>"><?= h($rot) ?></span><?php endif; ?>
          </a>
        </li>
    <?php endforeach; if ($grupo !== null) { echo '</ol>'; } ?>
  </aside>
</div>

<?php /* O texto fica embaixo, na largura toda da página (sob o vídeo e a lista de aulas), e não preso à coluna do vídeo. */ ?>
<div class="aula-texto">
  <?php if ($paragrafos !== []): ?>
  <section class="bloco leitura" aria-labelledby="t-resumo">
    <h2 id="t-resumo">Resumo</h2>
    <?php foreach ($paragrafos as $par): ?><p><?= nl2br(h($par), false) ?></p><?php endforeach; ?>
  </section>
  <?php endif; ?>

  <section class="bloco leitura" aria-labelledby="t-assunto">
    <h2 id="t-assunto">Sobre o assunto: <?= h($aula['assunto_nome']) ?></h2>
    <?php if (!empty($aula['assunto_descricao'])): ?><p class="lead"><?= h($aula['assunto_descricao']) ?></p><?php endif; ?>
    <?php $textoApoio = texto_apoio_html($aula['assunto_texto'] ?? null); ?>
    <?php if ($textoApoio !== ''): ?>
      <div class="texto-apoio"><?= $textoApoio ?></div>
      <p class="meta">Este texto é um material de apoio escrito para este projeto. Ele resume o assunto, mas não substitui a aula nem o livro didático, e ainda não foi revisado por um professor. Se encontrar algum erro, avise quem administra o site.</p>
    <?php endif; ?>

    <?php if ($habilidades !== []): ?>
      <h3>Habilidades da Matriz de Referência que este assunto trabalha</h3>
      <ul class="lista-hab">
        <?php foreach ($habilidades as $hb): ?>
          <li><strong><?= h($hb['codigo']) ?></strong> <?= h($hb['descricao']) ?></li>
        <?php endforeach; ?>
      </ul>
      <p class="meta">A ligação entre o assunto e as habilidades é uma sugestão deste projeto, ainda não conferida por um professor.
        <?php if ($fonteMatriz): ?>Texto das habilidades: <?= h($fonteMatriz) ?><?= $enderecoMatriz ? ' (' . h($enderecoMatriz) . ')' : '' ?><?= $licencaMatriz ? '. ' . h($licencaMatriz) : '' ?>.<?php endif; ?></p>
    <?php endif; ?>
    <?php if ($competencias !== []): ?>
      <h3>Competências da redação que este assunto trabalha</h3>
      <ul class="lista-hab">
        <?php foreach ($competencias as $c): ?>
          <li><strong>Competência <?= (int) $c['numero'] ?></strong> <?= h($c['titulo']) ?></li>
        <?php endforeach; ?>
      </ul>
      <p class="meta">Fonte: Cartilha do Participante, Inep.</p>
    <?php endif; ?>
  </section>
</div>
<?php if (ia_configurada()): ?>
<?php
    $iaUid = ia_usuario_id();
    $iaMsgs = $iaUid !== null ? ia_mensagens($iaUid, (int) $aula['assunto_id']) : [];
    $iaConsentiu = $iaUid !== null && ia_consentiu();
?>
<aside class="chat" id="chat" aria-label="Dúvidas sobre <?= h($aula['assunto_nome']) ?>"
       data-aula="<?= (int) $aula['id'] ?>" data-url-perguntar="<?= h(u('ia-perguntar.php')) ?>"
       data-url-consentir="<?= h(u('ia-consentir.php')) ?>" data-url-util="<?= h(u('ia-util.php')) ?>"
       data-csrf="<?= h(csrf_token()) ?>" data-consentiu="<?= $iaConsentiu ? '1' : '0' ?>">
  <button type="button" class="chat__abrir" id="chat-abrir" aria-expanded="false" aria-controls="chat-painel">
    <span aria-hidden="true">💬</span> Tirar dúvida com IA
  </button>
  <div class="chat__painel" id="chat-painel" role="dialog" aria-modal="false" aria-labelledby="chat-titulo" hidden>
    <div class="chat__topo">
      <h2 id="chat-titulo">Dúvidas: <?= h($aula['assunto_nome']) ?></h2>
      <button type="button" class="chat__fechar" id="chat-fechar" aria-label="Fechar o chat">×</button>
    </div>
    <?php if ($iaUid === null): ?>
      <p class="chat__aviso">Para tirar dúvidas, <a href="<?= h(u('entrar.php')) ?>">entre na sua conta</a>. Assim o seu histórico fica só com você.</p>
    <?php else: ?>
      <div class="chat__msgs" id="chat-msgs" role="log" aria-live="polite" aria-relevant="additions">
        <?php if ($iaMsgs === []): ?>
          <p class="chat__vazio" id="chat-vazio">Pergunte o que não ficou claro no vídeo ou no texto deste assunto. O professor-IA responde com base no texto de apoio e cita as fontes.</p>
        <?php endif; ?>
        <?php foreach ($iaMsgs as $m): ?>
          <div class="chat__msg chat__msg--aluno"><p><?= nl2br(h((string) $m['pergunta']), false) ?></p></div>
          <div class="chat__msg chat__msg--ia" data-mensagem="<?= (int) $m['id'] ?>">
            <?= ia_texto_html((string) $m['resposta']) ?>
            <p class="chat__rotulo"><?= h((string) $m['rotulo']) ?></p>
            <?php $iaFontes = json_decode((string) $m['fontes'], true) ?: []; if ($iaFontes !== []): ?>
              <details class="chat__fontes"><summary>Fontes (<?= count($iaFontes) ?>)</summary>
                <?php foreach ($iaFontes as $f): ?><p>[<?= (int) ($f['n'] ?? 0) ?>] <?= h((string) ($f['titulo'] ?? '')) ?> · <?= h((string) ($f['fonte'] ?? '')) ?></p><?php endforeach; ?>
              </details>
            <?php endif; ?>
            <?php if ($m['origem'] !== 'trechos' && $m['origem'] !== 'recusa'): ?>
              <p class="chat__util"><button type="button" data-util="1" aria-pressed="<?= (int) $m['util'] === 1 ? 'true' : 'false' ?>">Ajudou</button>
                <button type="button" data-util="-1" aria-pressed="<?= (int) $m['util'] === -1 ? 'true' : 'false' ?>">Não ajudou</button></p>
            <?php endif; ?>
          </div>
        <?php endforeach; ?>
      </div>
      <div class="chat__consent" id="chat-consent"<?= $iaConsentiu ? ' hidden' : '' ?>>
        <label><input type="checkbox" id="chat-aceito"> Aceito enviar a minha dúvida a um provedor de inteligência artificial, que pode ficar em outro país, para gerar a resposta. Não escreva dados pessoais.</label>
        <p class="meta">Sem o aceite, o chat mostra só trechos do texto de apoio. <a href="<?= h(u('privacidade.php')) ?>">Como tratamos isso</a>.</p>
      </div>
      <form class="chat__form" id="chat-form">
        <label for="chat-pergunta" class="so-leitor">Sua dúvida</label>
        <textarea id="chat-pergunta" name="pergunta" rows="2" maxlength="600" required placeholder="Ex.: não entendi como se calcula…"></textarea>
        <button type="submit" class="btn" id="chat-enviar">Enviar</button>
      </form>
      <p class="chat__aviso">Resposta gerada por inteligência artificial, conferida só contra as fontes do projeto e não revisada por um professor. Pode errar: confirme na aula. Para dúvidas aprofundadas, procure um professor.<?php if (ia_limite_diario() > 0 && !eh_admin()): ?> Cada pessoa tem até <?= (int) ia_limite_diario() ?> respostas com IA por dia.<?php endif; ?></p>
    <?php endif; ?>
  </div>
</aside>
<script src="<?= h(u('assets/js/chat.js')) ?>" defer></script>
<?php endif; ?>
<?php fechar_app();
