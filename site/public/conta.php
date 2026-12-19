<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Minha conta: dados guardados, trocar a senha (contas com senha), lembretes por e-mail (e-mail confirmado) e exclusão da conta. */
iniciar_sessao(true);
$u = usuario_atual();
if ($u === null) {
    redirecionar(contas_ativas() ? 'entrar.php' : 'admin/login.php');
}
$ehAluno = $u['papel'] === 'aluno';
$ehGoogle = !empty($u['google_sub']);
$comSenha = $ehAluno && !$ehGoogle;                 // conta criada com e-mail e senha
$verificado = (int) ($u['email_verificado'] ?? 0) === 1;
$erroSenha = '';

if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    $acao = (string) ($_POST['acao'] ?? '');
    if ($acao === 'lembretes' && $ehAluno && $verificado) {
        $liga = !empty($_POST['lembretes']) ? 1 : 0;
        db()->prepare('UPDATE usuarios SET lembretes = :l WHERE id = :id')->execute([':l' => $liga, ':id' => $u['id']]);
        flash('ok', $liga ? 'Lembretes por e-mail ligados.' : 'Lembretes por e-mail desligados.');
        redirecionar('conta.php');
    }
    if (in_array($acao, ['ia_apagar', 'ia_consentimento', 'ia_desconectar'], true) && $ehAluno) {
        if ($acao === 'ia_apagar') {
            $n = ia_apagar_historico((int) $u['id']);
            flash('ok', $n > 0 ? 'Histórico de dúvidas apagado.' : 'Você não tinha histórico de dúvidas.');
        } elseif ($acao === 'ia_consentimento') {
            ia_consentir(!empty($_POST['aceito']));
            flash('ok', !empty($_POST['aceito']) ? 'Aceite registrado: o chat pode gerar respostas com IA.' : 'Aceite retirado: o chat mostra só trechos do texto de apoio.');
        } else {
            db()->prepare('UPDATE usuarios SET ia_chave = NULL, ia_conectada_em = NULL WHERE id = :id')->execute([':id' => (int) $u['id']]);
            flash('ok', 'Conta do OpenRouter desconectada. Para revogar a chave de vez, apague-a também no painel do OpenRouter.');
        }
        redirecionar('conta.php');
    }
    if ($acao === 'senha' && $comSenha) {
        $st = db()->prepare('SELECT senha_hash FROM usuarios WHERE id = :id');
        $st->execute([':id' => $u['id']]);
        $atual = (string) ($_POST['senha_atual'] ?? '');
        $nova = (string) ($_POST['senha_nova'] ?? '');
        $chaveTroca = hash('sha256', 'troca|' . $u['id']);
        $desde = time() - (int) config('login_janela_seg');
        if (contar_tentativas(db(), $chaveTroca, $desde) >= (int) config('login_max_tentativas')) {
            http_response_code(429);
            $erroSenha = 'Muitas tentativas. Aguarde alguns minutos.';
        } elseif (!password_verify($atual, (string) $st->fetchColumn())) {
            registrar_falha(db(), $chaveTroca);
            $erroSenha = 'A senha atual não confere.';
        } elseif (($m = senha_invalida($nova, (string) $u['email'])) !== null) {
            $erroSenha = $m;
        } elseif (!hash_equals($nova, (string) ($_POST['senha_nova2'] ?? ''))) {
            $erroSenha = 'As duas senhas novas não são iguais.';
        } else {
            db()->prepare('UPDATE usuarios SET senha_hash = :h WHERE id = :id')
                ->execute([':h' => password_hash($nova, PASSWORD_DEFAULT), ':id' => $u['id']]);
            session_regenerate_id(true);
            flash('ok', 'Senha trocada.');
            redirecionar('conta.php');
        }
    } elseif ($acao === 'excluir' && $ehAluno && !empty($_POST['confirmo'])) {
        excluir_conta_aluno((int) $u['id']);
        encerrar_sessao();
        header('Location: ' . u('index.php'), true, 303);
        exit;
    } elseif ($acao !== 'senha') {
        http_response_code(400);
        flash('erro', 'Pedido inválido. Marque a confirmação para excluir a conta.');
        redirecionar('conta.php');
    }
}

$totalConcluidas = 0;
if ($ehAluno) {
    $st = db()->prepare("SELECT COUNT(*) FROM progresso WHERE usuario_id = :u AND status = 'concluida'");
    $st->execute([':u' => $u['id']]);
    $totalConcluidas = (int) $st->fetchColumn();
}
$smtp = trim((string) config('smtp_host')) !== '';

abrir_app('Minha conta', 'conta');
echo flash_html();
?>
<h1>Minha conta</h1>

<section class="cartao bloco" aria-labelledby="t-dados">
  <h2 id="t-dados">Seus dados</h2>
  <dl class="dados">
    <dt>Nome</dt><dd><?= h($u['nome']) ?></dd>
    <dt>E-mail</dt><dd><?= h($u['email']) ?></dd>
    <dt>Como você entra</dt><dd><?= $ehGoogle ? 'Com a sua conta do Google' : ($ehAluno ? 'Com e-mail e senha' : 'Com senha (administração)') ?></dd>
    <?php if ($ehAluno): ?><dt>Aulas concluídas</dt><dd><?= $totalConcluidas ?></dd><?php endif; ?>
  </dl>
  <?php if ($ehGoogle): ?>
    <p class="meta">O site guarda só o seu nome, o seu e-mail e o identificador da sua conta Google, além do seu progresso nas aulas. Não guarda senha
    do Google nem acessa seus e-mails, contatos ou agenda.</p>
  <?php elseif ($comSenha): ?>
    <p class="meta">O site guarda o seu nome, o seu e-mail, uma versão embaralhada (hash) da sua senha e o seu progresso. A senha em si não fica guardada.</p>
  <?php endif; ?>
</section>

<?php if ($comSenha && google_ativo()): ?>
<section class="cartao bloco" aria-labelledby="t-conectar">
  <h2 id="t-conectar">Conectar ao Google</h2>
  <p>Conecte esta conta ao Google para ter <strong>mais segurança</strong> (o Google confirma o seu e-mail e protege o acesso), entrar com um clique e poder
  receber lembretes por e-mail. O seu progresso é mantido, desde que a conta do Google use o mesmo e-mail (<strong><?= h($u['email']) ?></strong>).</p>
  <p><a class="btn" href="<?= h(u('google-entrar.php')) ?>">Conectar com o Google</a></p>
</section>
<?php endif; ?>

<?php if ($comSenha): ?>
<section class="cartao bloco" aria-labelledby="t-senha">
  <h2 id="t-senha">Trocar a senha</h2>
  <?php if ($erroSenha !== ''): ?><div class="aviso aviso--erro" role="alert"><p><?= h($erroSenha) ?></p></div><?php endif; ?>
  <form method="post" action="" class="form-aula">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="senha">
    <div class="campo"><label for="senha_atual">Senha atual</label>
      <input id="senha_atual" name="senha_atual" type="password" autocomplete="current-password" required maxlength="1024"></div>
    <div class="campo"><label for="senha_nova">Senha nova</label>
      <input id="senha_nova" name="senha_nova" type="password" autocomplete="new-password" required minlength="<?= SENHA_MIN ?>" maxlength="<?= SENHA_MAX_BYTES ?>"></div>
    <div class="campo"><label for="senha_nova2">Repita a senha nova</label>
      <input id="senha_nova2" name="senha_nova2" type="password" autocomplete="new-password" required maxlength="<?= SENHA_MAX_BYTES ?>"></div>
    <div class="acoes-form"><button type="submit" class="btn">Trocar a senha</button></div>
  </form>
</section>
<?php endif; ?>

<?php if ($ehAluno && ia_configurada()): ?>
<?php $iaDados = ia_dados_usuario((int) $u['id']); $iaConsentiu = !empty($iaDados['ia_consentimento_em']);
      $iaTotal = (int) db()->query('SELECT COUNT(*) FROM chat_mensagens WHERE usuario_id = ' . (int) $u['id'])->fetchColumn(); ?>
<section class="cartao bloco" aria-labelledby="t-ia">
  <h2 id="t-ia">Chat de dúvidas com IA</h2>
  <p>Em cada aula há um chat para tirar dúvidas do assunto. A pergunta é enviada a um provedor de inteligência artificial, que pode ficar em outro país, para gerar a resposta,
  <strong>só com o seu aceite</strong>. Veja a <a href="<?= h(u('privacidade.php')) ?>">política de privacidade</a>.</p>
  <form method="post" action="" class="form-aula">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="ia_consentimento">
    <div class="campo campo--check">
      <input id="ia_aceito" name="aceito" type="checkbox" value="1" <?= $iaConsentiu ? 'checked' : '' ?>>
      <label for="ia_aceito">Aceito enviar as minhas dúvidas ao provedor de IA</label>
    </div>
    <div class="acoes-form"><button type="submit" class="btn">Salvar</button></div>
  </form>
  <form method="post" action="" class="form-aula">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="ia_apagar">
    <p class="meta">Você tem <?= $iaTotal ?> mensagem(ns) guardada(s) no histórico.</p>
    <div class="acoes-form"><button type="submit" class="btn btn--secundario">Apagar o meu histórico de dúvidas</button></div>
  </form>
  <?php if (ia_conta_propria_ativa()): ?>
    <h3>Usar a minha conta do OpenRouter</h3>
    <?php if (!empty($iaDados['ia_chave'])): ?>
      <p>Conectada em <?= h(date('d/m/Y', (int) $iaDados['ia_conectada_em'])) ?>. As suas dúvidas usam a <strong>sua</strong> conta (e o seu saldo).</p>
      <form method="post" action="">
        <?= csrf_campo() ?><input type="hidden" name="acao" value="ia_desconectar">
        <button type="submit" class="btn btn--secundario">Desconectar</button>
      </form>
    <?php else: ?>
      <p>Em vez da conta do site, você pode conectar a sua conta do OpenRouter: aparece a tela do OpenRouter, você escolhe a conta e autoriza, sem colar nenhuma chave aqui.
      O site guarda a chave cifrada; você pode desconectar quando quiser.</p>
      <form method="post" action="<?= h(u('ia-conectar.php')) ?>">
        <?= csrf_campo() ?>
        <button type="submit" class="btn">Conectar com o OpenRouter</button>
      </form>
    <?php endif; ?>
  <?php endif; ?>
</section>
<?php endif; ?>

<?php if ($ehAluno): ?>
<section class="cartao bloco" aria-labelledby="t-lemb">
  <h2 id="t-lemb">Lembretes por e-mail</h2>
  <?php if (!$verificado): ?>
    <p>Os lembretes só existem para contas que entram pelo Google, porque o Google confirma que o e-mail é seu. O e-mail de uma conta criada com senha
    <strong>não é confirmado</strong>, então o site não envia mensagens para ele.</p>
  <?php else: ?>
    <p>Receba um e-mail por dia com a aula para continuar e o seu progresso. Você pode desligar quando quiser.</p>
    <?php if (!$smtp): ?>
      <div class="aviso" role="status"><p>Este site ainda <strong>não tem servidor de e-mail configurado</strong>: se você ligar os lembretes, as mensagens
      ficam salvas em arquivo no servidor e não são enviadas. Quem administra o site configura o envio em <code>site/README.md</code>.</p></div>
    <?php endif; ?>
    <form method="post" action="" class="form-aula">
      <?= csrf_campo() ?>
      <input type="hidden" name="acao" value="lembretes">
      <div class="campo campo--check">
        <input id="lembretes" name="lembretes" type="checkbox" value="1" <?= (int) $u['lembretes'] === 1 ? 'checked' : '' ?>>
        <label for="lembretes">Quero receber lembretes de estudo no e-mail <?= h($u['email']) ?></label>
      </div>
      <div class="acoes-form"><button type="submit" class="btn">Salvar</button></div>
    </form>
  <?php endif; ?>
</section>

<section class="cartao bloco" aria-labelledby="t-excl">
  <h2 id="t-excl">Excluir minha conta</h2>
  <p>Apaga o seu nome, o seu e-mail e todo o seu progresso deste site. Não dá para desfazer.<?= $ehGoogle ? ' (Não apaga a sua conta do Google.)' : '' ?></p>
  <form method="post" action="" class="form-aula">
    <?= csrf_campo() ?>
    <input type="hidden" name="acao" value="excluir">
    <div class="campo campo--check">
      <input id="confirmo" name="confirmo" type="checkbox" value="1">
      <label for="confirmo">Entendi e quero excluir a minha conta e os meus dados</label>
    </div>
    <div class="acoes-form"><button type="submit" class="btn btn--perigo">Excluir minha conta</button></div>
  </form>
</section>
<?php endif; ?>
<?php fechar_app();
