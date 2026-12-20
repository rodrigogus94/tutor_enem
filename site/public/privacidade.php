<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';

/** Política de privacidade (o Google exige uma página pública para publicar o login). Descreve o que o site de fato faz. */
$contato = trim((string) config('contato_email'));
abrir_simples('Política de privacidade', true);
?>
<h1>Política de privacidade</h1>
<p class="meta">Atualizada em 18/12/2026.</p>

<div class="leitura">
  <h2>O que o Tutor Enem é</h2>
  <p>Um site de estudo para o Enem: videoaulas do YouTube organizadas por área e assunto, um painel de progresso e um calendário de estudo. Você pode usá-lo
  <strong>sem criar conta</strong>. Criar conta (com e-mail e senha ou com o Google) é opcional e serve para guardar o seu progresso; só as contas do Google podem, se você quiser, receber lembretes por e-mail.</p>

  <h2>Quais dados guardamos</h2>
  <ul>
    <li><strong>Se você entrar com o Google:</strong> o seu nome, o seu e-mail e o identificador da sua conta Google, que recebemos do Google com a sua autorização.
    Pedimos apenas as permissões básicas de identificação (<code>openid</code>, <code>email</code> e <code>profile</code>). <strong>Não</strong> temos acesso à sua senha do Google,
    aos seus e-mails, contatos, agenda ou arquivos, e <strong>não guardamos</strong> chaves de acesso do Google.</li>
    <li><strong>Se você criar conta com e-mail e senha:</strong> o seu e-mail, o seu nome (opcional) e uma versão embaralhada (hash) da senha, nunca a senha em si.
    Não confirmamos o e-mail e <strong>não enviamos e-mails</strong> para essas contas.</li>
    <li><strong>O seu progresso:</strong> quais aulas você marcou como em andamento ou concluídas, e quando.</li>
    <li><strong>Respostas das questões (quando ligado):</strong> qual questão do Enem você respondeu, qual alternativa marcou, se acertou e quando; só para mostrar o seu histórico e escolher as próximas questões. Não há ranking nem comparação com outras pessoas.</li>
    <li><strong>Lembretes (opcional):</strong> se você ligar, guardamos só a sua escolha e a data do último lembrete enviado.</li>
    <li><strong>Chat de dúvidas com IA (quando ligado):</strong> a sua pergunta, o texto de apoio do assunto e as últimas trocas do chat são enviados ao provedor de IA (por padrão, o DeepSeek, uma empresa da China) <strong>só depois do seu aceite</strong>, para gerar a resposta. Não escreva dados pessoais. Para proteger o custo do serviço, cada pessoa tem um limite de respostas com IA por dia (o site mostra quando está perto). As perguntas e as respostas ficam guardadas no seu histórico neste site (por assunto) e uma resposta pode ser reaproveitada para outras pessoas que façam a mesma pergunta; nesse caso, só a pergunta e a resposta ficam guardadas, sem o seu nome. Você pode apagar o seu histórico e retirar o aceite em Minha conta. Se você conectar a sua própria conta do OpenRouter, a pergunta passa por ele e a chave fica guardada cifrada, até você desconectar.</li>
    <li><strong>Cronograma até o Enem (quando ligado):</strong> as datas, os dias da semana e o tempo por dia que você escolher e o cronograma gerado ficam guardados na sua conta (um por pessoa; gerar de novo substitui, e apagar a conta leva junto). Se você escrever um objetivo e <strong>aceitar</strong>, só esse texto (até 300 caracteres) e a lista de assuntos do site são enviados ao provedor de IA, para ajustar as prioridades; as datas são calculadas pelo site. Sem aceite, o cronograma sai com prioridades iguais e nada é enviado.</li>
    <li><strong>Tema claro/escuro:</strong> se você usar o botão de tema, a sua escolha fica guardada só no seu navegador (armazenamento local), para ser lembrada na próxima visita. Ela não é enviada ao site.</li>
    <li><strong>Cookie de sessão:</strong> um cookie técnico, necessário para manter você conectado. Não usamos cookies de publicidade nem de rastreamento.</li>
  </ul>

  <h2>Para que usamos</h2>
  <p>Apenas para: identificar você ao entrar, mostrar o seu progresso e o seu calendário e, se você entrou pelo Google e tiver ligado, enviar o lembrete diário por e-mail.
  <strong>Não vendemos, não alugamos e não compartilhamos</strong> os seus dados com terceiros para publicidade ou qualquer outro fim, e não usamos ferramentas de análise de audiência.</p>

  <h2>Serviços de terceiros</h2>
  <ul>
    <li><strong>Google:</strong> para o login. O Google trata os seus dados conforme a política dele.</li>
    <li><strong>YouTube:</strong> os vídeos tocam no player oficial, no modo de privacidade aprimorada (<code>youtube-nocookie.com</code>). Ao assistir, o YouTube pode tratar dados conforme a política dele.</li>
  </ul>

  <h2>Por quanto tempo e os seus direitos</h2>
  <p>Mantemos os dados enquanto a sua conta existir. Você pode, a qualquer momento, em <strong>Minha conta</strong>: desligar os lembretes e
  <strong>excluir a conta</strong>, o que apaga o seu nome, o seu e-mail e todo o seu progresso deste site. Você também pode retirar o acesso do aplicativo
  na página de permissões da sua conta Google. Nos termos da LGPD, você pode pedir acesso, correção ou eliminação dos seus dados<?= $contato !== '' ? ' pelo e-mail ' . h($contato) : '' ?>.</p>

  <h2>Segurança</h2>
  <p>A conexão com o site deve ser feita por HTTPS. As senhas são guardadas só como hash e há limite de tentativas de entrada e de criação de contas. A entrada pelo Google usa mecanismos de proteção contra falsificação de pedidos. O acesso de administração é separado e
  nunca é concedido por quem entra com o Google.</p>
  <?php if ($contato !== ''): ?>
    <h2>Contato</h2>
    <p>Dúvidas ou pedidos sobre os seus dados: <a href="mailto:<?= h($contato) ?>"><?= h($contato) ?></a>.</p>
  <?php endif; ?>
  <p class="meta">Projeto educacional. Os vídeos pertencem aos seus autores e canais no YouTube; o site não os copia nem os baixa.</p>
</div>
<p><a class="btn" href="<?= h(u('index.php')) ?>">Voltar ao início</a></p>
<?php
fechar_simples();
