<?php
declare(strict_types=1);
require __DIR__ . '/../../app/layout.php';

iniciar_sessao(true);
header('Cache-Control: no-store');

if (usuario_atual() !== null) {
    redirecionar('admin/aulas.php');
}

$erro = '';
$email = '';
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    $email = trim((string) ($_POST['email'] ?? ''));
    $resultado = tentar_login($email, (string) ($_POST['senha'] ?? ''), 'admin');
    if ($resultado['ok']) {
        $destino = destino_seguro((string) ($_GET['next'] ?? ''));
        if ($destino !== null) {
            header('Location: ' . $destino, true, 303);
            exit;
        }
        redirecionar('admin/aulas.php');
    }
    $erro = $resultado['mensagem'];
    if (!empty($resultado['bloqueado'])) {
        http_response_code(429);
        header('Retry-After: ' . (int) config('login_janela_seg'));
    }
}

abrir_simples('Entrar');
?>
  <h1>Entrar</h1>
  <p class="subtitulo">Acesso da administração do Tutor Enem.</p>

  <?php if ($erro !== ''): ?>
    <div class="aviso aviso--erro" role="alert"><p><?= h($erro) ?></p></div>
  <?php endif; ?>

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
  <p class="meta"><a href="<?= h(u('index.php')) ?>">Voltar ao site</a></p>
<?php fechar_simples();
