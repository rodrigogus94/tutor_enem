<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Criar conta com e-mail e senha (ou com o Google). */
iniciar_sessao(true);
header('Cache-Control: no-store');
if (!contas_ativas()) {
    http_response_code(404);
    abrir_simples('Criar conta');
    echo '<h1>Criar conta</h1><div class="aviso" role="status"><p>Neste site não há contas: o estudo é feito neste computador, sem login.</p></div>'
       . '<p><a class="btn" href="' . h(u('index.php')) . '">Voltar</a></p>';
    fechar_simples();
    exit;
}
if (usuario_atual() !== null) {
    redirecionar(eh_admin() ? 'admin/aulas.php' : 'painel.php');
}

$erros = [];
$aviso = '';
$v = ['nome' => '', 'email' => ''];
if (cadastro_ativo() && ($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    csrf_exigir();
    $v['nome'] = trim((string) ($_POST['nome'] ?? ''));
    $v['email'] = email_normalizado((string) ($_POST['email'] ?? ''));
    $senha = (string) ($_POST['senha'] ?? '');
    $repete = (string) ($_POST['senha2'] ?? '');

    if (!email_valido($v['email'])) {
        $erros['email'] = 'Digite um e-mail válido, como nome@exemplo.com.';
    }
    if (mb_strlen($v['nome']) > 120 || !mb_check_encoding($v['nome'], 'UTF-8')) {
        $erros['nome'] = 'O nome pode ter até 120 caracteres.';
    }
    if (($m = senha_invalida($senha, $v['email'])) !== null) {
        $erros['senha'] = $m;
    } elseif (!hash_equals($senha, $repete)) {
        $erros['senha2'] = 'As duas senhas não são iguais.';
    }
    if ($erros === []) {
        $r = cadastro_criar($v['email'], $senha, $v['nome']);
        if ($r === 'limite') {
            http_response_code(429);
            header('Retry-After: ' . (int) config('login_janela_seg'));
            $aviso = 'Muitas contas criadas a partir deste endereço. Aguarde alguns minutos e tente de novo.';
        } elseif ($r === 'email_em_uso') {
            // resposta genérica de propósito: não confirma a estranhos se um e-mail tem conta
            $aviso = 'Não foi possível criar a conta com esse e-mail. Se você já tem conta, use "Entrar".';
        } else {
            google_abrir_sessao($r);
            flash('ok', 'Conta criada. Bem-vindo(a), ' . $r['nome'] . '!');
            redirecionar('painel.php');
        }
    }
}

function erro_do_campo(array $erros, string $c): string
{
    return isset($erros[$c]) ? '<p class="campo__erro" id="erro-' . h($c) . '">' . h($erros[$c]) . '</p>' : '';
}
function attr_do_campo(array $erros, string $c): string
{
    return isset($erros[$c]) ? ' aria-invalid="true" aria-describedby="erro-' . h($c) . '"' : '';
}

abrir_simples('Criar conta');
?>
  <h1>Criar conta</h1>
  <p class="subtitulo">Guarde o seu progresso e use o calendário de estudo.</p>

  <?php if ($aviso !== ''): ?>
    <div class="aviso aviso--erro" role="alert"><p><?= h($aviso) ?></p></div>
  <?php elseif ($erros !== []): ?>
    <div class="aviso aviso--erro" role="alert"><p><strong>Corrija os campos indicados.</strong></p></div>
  <?php endif; ?>

  <?php if (google_ativo()): ?>
    <p><a class="btn btn--grande btn--google" href="<?= h(u('google-entrar.php')) ?>">Continuar com o Google</a></p>
  <?php endif; ?>

  <?php if (cadastro_ativo()): ?>
    <?php if (google_ativo()): ?><p class="meta separador-ou">ou crie uma conta com e-mail e senha</p><?php endif; ?>
    <form method="post" action="" novalidate class="cartao form-login">
      <?= csrf_campo() ?>
      <div class="campo">
        <label for="nome">Nome (opcional)</label>
        <input id="nome" name="nome" type="text" autocomplete="name" maxlength="120" value="<?= h($v['nome']) ?>"<?= attr_do_campo($erros, 'nome') ?>>
        <?= erro_do_campo($erros, 'nome') ?>
      </div>
      <div class="campo">
        <label for="email">E-mail</label>
        <input id="email" name="email" type="email" autocomplete="username" required maxlength="254" value="<?= h($v['email']) ?>"<?= attr_do_campo($erros, 'email') ?>>
        <?= erro_do_campo($erros, 'email') ?>
      </div>
      <div class="campo">
        <label for="senha">Senha</label>
        <input id="senha" name="senha" type="password" autocomplete="new-password" required minlength="<?= SENHA_MIN ?>" maxlength="<?= SENHA_MAX_BYTES ?>"
               aria-describedby="dica-senha<?= isset($erros['senha']) ? ' erro-senha' : '' ?>"<?= isset($erros['senha']) ? ' aria-invalid="true"' : '' ?>>
        <p class="campo__dica" id="dica-senha">De <?= SENHA_MIN ?> a <?= SENHA_MAX_BYTES ?> caracteres. Evite senhas fáceis, como 12345678.</p>
        <?= erro_do_campo($erros, 'senha') ?>
      </div>
      <div class="campo">
        <label for="senha2">Repita a senha</label>
        <input id="senha2" name="senha2" type="password" autocomplete="new-password" required maxlength="<?= SENHA_MAX_BYTES ?>"<?= attr_do_campo($erros, 'senha2') ?>>
        <?= erro_do_campo($erros, 'senha2') ?>
      </div>
      <button type="submit" class="btn btn--grande">Criar conta</button>
    </form>
    <p class="meta">Já tem conta? <a href="<?= h(u('entrar.php')) ?>">Entrar</a>.</p>
    <p class="meta">Não confirmamos o seu e-mail e <strong>não enviamos e-mails</strong> para contas criadas com senha. Por isso não há "esqueci a senha":
    guarde a sua senha. Veja a <a href="<?= h(u('privacidade.php')) ?>">política de privacidade</a>.</p>
  <?php endif; ?>
  <p class="meta"><a href="<?= h(u('index.php')) ?>">Voltar ao site</a></p>
<?php fechar_simples();
