<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Começa o login com o Google. Só existe quando o ID e a chave do Google foram configurados. */
if (!google_ativo()) {
    http_response_code(404);
    abrir_simples('Entrar com Google');
    ?>
    <h1>Entrar com Google</h1>
    <div class="aviso" role="status">
      <p>O login com o Google ainda não foi configurado neste site. Quem administra precisa criar as credenciais no Google Cloud
      e informar o ID e a chave (veja <code>site/README.md</code>).</p>
    </div>
    <p><a class="btn" href="<?= h(u('index.php')) ?>">Voltar</a></p>
    <?php
    fechar_simples();
    exit;
}
$logado = usuario_atual();
if ($logado !== null && ($logado['papel'] !== 'aluno' || !empty($logado['google_sub']))) {
    redirecionar($logado['papel'] === 'admin' ? 'admin/aulas.php' : 'painel.php');   // aluno de e-mail e senha segue: vai ligar o Google
}
google_iniciar();
