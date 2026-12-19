<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Entrar como aluno: e-mail e senha, ou Google. (A administração usa /admin/login.php.) */
iniciar_sessao(true);
header('Cache-Control: no-store');
if (!contas_ativas()) {
    http_response_code(404);
    abrir_simples('Entrar');
    echo '<h1>Entrar</h1><div class="aviso" role="status"><p>Neste site não há contas: o estudo é feito neste computador, sem login.</p></div>'
       . '<p><a class="btn" href="' . h(u('index.php')) . '">Voltar</a></p>';
    fechar_simples();
    exit;
}
if (usuario_atual() !== null) {
    redirecionar(eh_admin() ? 'admin/aulas.php' : 'painel.php');
}

$erro = '';
$email = '';
if (cadastro_ativo() && ($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    $email = email_normalizado((string) ($_POST['email'] ?? ''));
    $resultado = tentar_login($email, (string) ($_POST['senha'] ?? ''), 'aluno');
    if ($resultado['ok']) {
        redirecionar('painel.php');
    }
    $erro = $resultado['mensagem'];
    if (!empty($resultado['bloqueado'])) {
        http_response_code(429);
        header('Retry-After: ' . (int) config('login_janela_seg'));
    }
}

abrir_simples('Entrar');
echo flash_html();
?>
  <h1>Entrar</h1>
  <p class="subtitulo">Entre para guardar o seu progresso e usar o calendário.</p>

  <?php if ($erro !== ''): ?>
    <div class="aviso aviso--erro" role="alert"><p><?= h($erro) ?></p></div>
  <?php endif; ?>

  <?php if (google_ativo()): ?>
    <p><a class="btn btn--grande btn--google" href="<?= h(u('google-entrar.php')) ?>">Entrar com o Google</a></p>
  <?php endif; ?>

  <?php if (cadastro_ativo()): ?>
    <?php if (google_ativo()): ?><p class="meta separador-ou">ou entre com e-mail e senha</p><?php endif; ?>
    <form method="post" action="" novalidate class="cartao form-login">
      <?= csrf_campo() ?>
      <div class="campo">
        <label for="email">E-mail</label>
        <input id="email" name="email" type="email" autocomplete="username" required maxlength="254" value="<?= h($email) ?>">
      </div>
      <div class="campo">
        <label for="senha">Senha</label>
        <input id="senha" name="senha" type="password" autocomplete="current-password" required maxlength="1024">
      </div>
      <button type="submit" class="btn btn--grande">Entrar</button>
    </form>
    <p class="meta">Ainda não tem conta? <a href="<?= h(u('cadastrar.php')) ?>">Criar conta</a>.
    Se esqueceu a senha, não há como recuperá-la por enquanto: crie uma conta nova com outro e-mail.</p>
  <?php endif; ?>
  <p class="meta"><a href="<?= h(u('index.php')) ?>">Voltar ao site</a> · <a href="<?= h(u('privacidade.php')) ?>">Privacidade</a></p>
<?php fechar_simples();
