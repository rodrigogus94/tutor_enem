# Login com Google para outras pessoas: passo a passo

Este guia tem duas partes: **A)** pegar o ID e a chave no Google e **B)** colocar o site num endereço que outras pessoas consigam abrir.
Os nomes dos menus do Google mudam de vez em quando; se algum não bater, procure pelo equivalente (hoje a área se chama **Google Auth Platform**).

> **Por que não basta `127.0.0.1`?** O endereço `http://127.0.0.1:8090` só existe no seu computador. Outras pessoas precisam de um endereço público com **HTTPS** e um **domínio**
> (o Google não aceita endereço numérico nem `http` fora do seu próprio computador). Para testar só você, o `127.0.0.1` continua servindo.

## A. Criar o ID e a chave no Google

1. Abra **https://console.cloud.google.com/** e entre com a conta que vai ser a dona do projeto.
2. No topo, clique no seletor de projeto > **Novo projeto**. Nome: `Tutor Enem`. Clique em **Criar** e depois **selecione** o projeto criado.
3. No menu (☰) vá em **APIs e serviços > Tela de permissão OAuth** (ou procure "Google Auth Platform" na busca). Se aparecer **Primeiros passos / Get started**, clique nele e preencha:
   - **Nome do app:** `Tutor Enem`
   - **E-mail para suporte do usuário:** o seu
   - **Público (Audience):** escolha **Externo** (qualquer pessoa com conta Google)
   - **Dados de contato:** o seu e-mail > aceite a política > **Criar**
4. Em **Identidade visual / Branding** preencha:
   - **Página inicial do app:** o endereço público do site (ex.: `https://tutorenem.exemplo.com.br`)
   - **Link da política de privacidade:** `https://SEU-DOMINIO/privacidade.php` (o site já traz essa página; configure `contato_email` para o seu e-mail aparecer nela)
   - **Domínios autorizados:** o domínio do site (ex.: `exemplo.com.br`, sem `https://`)
   - Logo é opcional.
5. Em **Acesso a dados / Data access > Adicionar ou remover escopos**, deixe **só** estes três (são os básicos, sem revisão do Google):
   `openid`, `.../auth/userinfo.email` e `.../auth/userinfo.profile`. **Não adicione mais nenhum.**
6. Em **Clientes / Clients > Criar cliente**:
   - **Tipo de aplicativo:** `Aplicativo da Web`
   - **Nome:** `Tutor Enem site`
   - **URIs de redirecionamento autorizados > Adicionar URI**, um por linha, **exatamente** assim (com `https`, sem barra no final):
     - `https://SEU-DOMINIO/google-callback.php`
     - `http://127.0.0.1:8090/google-callback.php` (opcional, para você testar no seu computador)
   - Deixe "Origens JavaScript autorizadas" **vazio** (o login acontece no servidor).
   - **Criar.** Aparece o **ID do cliente** (termina em `.apps.googleusercontent.com`) e a **Chave secreta do cliente**. **Copie a chave na hora**: em alguns casos o Google só a mostra nessa janela. Se perder, crie uma nova chave no mesmo cliente.
7. **Publicar para qualquer pessoa:** em **Público / Audience**, o status começa em **Testando**. Clique em **Publicar app** e confirme (**Em produção**).
   - Em "Testando" só entram os e-mails listados em **Usuários de teste** (até 100). Serve para um grupo pequeno de amigos: adicione os e-mails deles lá.
   - Em "Em produção", **qualquer** conta Google entra. Como o site só usa os escopos básicos, **não precisa de verificação/auditoria do Google**.
   - Sem a "verificação de marca" (opcional), o Google não mostra o nome e o logo do app na tela de permissão. Funciona do mesmo jeito.

## B. Colocar no servidor

1. O site precisa estar num endereço **HTTPS com domínio**. Opções:
   - **Hospedagem com PHP** (compartilhada ou VPS) com o domínio apontado. Pode usar SQLite ou MySQL (o esquema MySQL existe, mas **não foi executado num MySQL real** neste projeto).
   - **Túnel temporário** só para um teste curto (por exemplo, Cloudflare Tunnel ou ngrok), que dá um `https://...` apontando para o seu computador ligado. O endereço costuma mudar a cada vez (você teria de cadastrar o novo no passo 6) e o seu computador precisa ficar ligado e com o site rodando. Não foi testado neste projeto.
   - **Não deixe o servidor embutido do PHP (`php -S`) aberto na internet por muito tempo.** Ele serve para desenvolvimento.
2. No servidor, crie `site/app/config.local.php` (copie de `config.local.php.exemplo`) ou defina variáveis de ambiente:

   ```php
   <?php
   return [
       'google_client_id'     => 'SEU-ID.apps.googleusercontent.com',
       'google_client_secret' => 'SUA-CHAVE-SECRETA',
       'google_redirect_uri'  => 'https://SEU-DOMINIO/google-callback.php',
       'contato_email'        => 'seu-email@exemplo.com',
   ];
   ```
3. **Modo público:** defina `TUTOR_ALUNO_UNICO=0`. Isso é **obrigatório** em hospedagem pública: sem ele, o progresso de quem não entrou seria compartilhado. Com ele ligado, o site também **esconde** o plano e os provões do app local (que são do dono do computador).
4. Crie o banco (`database/instalar.php`) e **troque a senha do administrador** (`database/trocar-senha.php`). O admin é separado: quem entra pelo Google nunca vira administrador.
5. Em hospedagem, o PHP precisa da extensão `curl` e de certificados para falar com o Google (a maioria das hospedagens já vem pronta).
6. Abra o site pelo endereço público, clique em **Entrar com Google** e confira que volta ao Painel.

## B2. Usando o seu próprio computador como servidor (Tailscale Funnel)
O script `iniciar-publico.cmd` faz isso no Windows. **A lógica dele foi testada com um Tailscale de mentira; o Tailscale de verdade ainda não foi verificado**, então o primeiro uso é o teste final.

**Uma vez só:**
1. Instale o Tailscale (https://tailscale.com/download) e entre na sua conta.
2. No painel do Tailscale (https://login.tailscale.com/admin/dns), ligue o **MagicDNS** e o **HTTPS Certificates**. Na primeira vez que o script chamar o Funnel, o Tailscale mostra um link para você liberar o recurso na sua conta: clique e aceite.
3. Faça os passos 1 a 5 da parte A (Google Cloud). No passo 6, o URI de redirecionamento será o endereço que o script mostrar (`https://SEU-PC.SEU-TAILNET.ts.net/google-callback.php`). Rode o script uma vez para ver qual é. Se a porta 443 já estiver ocupada por outro projeto, use `iniciar-publico.cmd 8091 8443` (veja "Dar um endereço só para este projeto").
4. Copie `site\app\config.local.php.exemplo` para `site\app\config.local.php` e preencha o ID, a chave e o `contato_email` (você não precisa preencher `google_redirect_uri`: o script define).

**Cada vez que for testar:**
1. Abra um terminal na pasta `site` e rode `iniciar-publico.cmd` (ou dê dois cliques).
2. Na **primeira** vez ele cria um banco **separado** do seu banco pessoal (`database\teste-publico.sqlite`) e mostra a senha do administrador **uma única vez**: anote.
3. Ele sobe o site em modo público (progresso só de quem entra pelo Google, nada do app local, cookie `Secure`) e chama `tailscale funnel`. A janela mostra o endereço público. **Mantenha-a aberta.**
4. Para encerrar: `Ctrl+C` na janela (ou `parar-publico.cmd`). Depois confira com `tailscale funnel status` que nada ficou publicado.

**Dar um endereço só para este projeto.** No Funnel o endereço é sempre `NOME-DA-MAQUINA.NOME-DA-REDE.ts.net` (+ porta, se não for a 443); não dá para inventar outro nome. Se o endereço atual já serve outro projeto:
1. Veja o que está publicado: `tailscale funnel status`.
2. **Opção mais simples e segura: mesmo nome, outra porta pública.** O Funnel aceita 443, 8443 e 10000. Rode `iniciar-publico.cmd 8091 8443`: o endereço fica `https://SEU-PC.SEU-TAILNET.ts.net:8443/`, e o outro projeto (na 443) não é tocado. Cadastre no Google o URI com a porta (`https://SEU-PC.SEU-TAILNET.ts.net:8443/google-callback.php`).
3. **Outra opção: renomear a máquina** (`tailscale set --hostname=tutor-enem`, ou no painel do Tailscale em Machines > Edit machine name). O endereço passa a ser `https://tutor-enem.SEU-TAILNET.ts.net/`, **mas o nome antigo deixa de existir para tudo** (inclusive o outro projeto) e o nome da máquina vai para um registro público de certificados.
4. `tailscale funnel reset` apaga TODA a configuração de Funnel/Serve desta máquina: só use se o que está lá for lixo seu.

**Cuidados:** o seu computador precisa ficar ligado e acordado; só a porta do site é publicada (o app de questões e o seu banco pessoal ficam de fora); o servidor embutido do PHP é para poucas pessoas por algumas horas; o Funnel tem limite de banda do Tailscale; o painel de administração fica acessível pela internet, então **troque a senha do admin** (`database\trocar-senha.php --db=...`).

## Trocar a senha do administrador (passo a passo)
O administrador é a conta que gerencia aulas e assuntos em `/admin/login.php`. Ela é **separada** do login do Google: quem entra pelo Google nunca vira administrador. A senha dele é gerada **uma única vez**, quando o banco é criado, e fica guardada só como "hash" (não dá para ler). Se você perdeu a anotação ou quer uma nova, **não existe "recuperar"**: o jeito é gerar outra, e a antiga deixa de valer na hora.

1. Abra um terminal (PowerShell ou Prompt de Comando) **na pasta `site`**. No VS Code: menu **Terminal > Novo terminal** e rode `cd C:\Users\Rodri\Desktop\tutor_enem\site`.
2. Rode o comando para o **banco do teste público** (o que o `iniciar-publico.cmd` usa):

   ```
   php -d extension=pdo_sqlite -d extension=sqlite3 database\trocar-senha.php --db="C:\Users\Rodri\Desktop\tutor_enem\site\database\teste-publico.sqlite"
   ```

   Para o banco **pessoal** (o do uso normal, `tutor.sqlite`), rode o mesmo comando **sem** a parte `--db=...`.
3. A tela mostra algo assim (a senha de verdade é diferente a cada vez):

   ```
   Senha trocada para admin@tutor.local. Anote agora (não será mostrada de novo):
     senha: Ab3dEf5hIj7LmNoP
   ```
4. **Anote a senha na hora** (de preferência num gerenciador de senhas). Ela tem 16 letras e números, é aleatória e não dá para escolher a sua. Se fechar o terminal sem anotar, rode o comando de novo para gerar outra.
5. Entre em `https://SEU-ENDERECO/admin/login.php` com o e-mail `admin@tutor.local` e a senha nova.

Detalhes que ajudam:
- **Não precisa parar o site.** Pode trocar com o `iniciar-publico.cmd` rodando.
- Para um administrador com outro e-mail, acrescente `--email=outro@exemplo.com`.
- O comando também **limpa os bloqueios de tentativas de login** (útil se você errou a senha várias vezes e o site mandou esperar).
- Não apaga aulas, assuntos, contas do Google nem progresso: mexe só na senha.
- Se aparecer "Não existe usuário com o e-mail ...", o e-mail está errado ou o `--db` aponta para outro arquivo. Confira o caminho entre aspas.
- Se aparecer erro de "could not find driver", faltou o trecho `-d extension=pdo_sqlite -d extension=sqlite3`.
- **Nunca cole a senha no chat, em e-mail ou em captura de tela.** Se isso acontecer, troque de novo.

## Erros comuns

| Mensagem do Google | Causa | O que fazer |
|---|---|---|
| `redirect_uri_mismatch` | O endereço de retorno do site é diferente do cadastrado | Cadastre **exatamente** o mesmo (esquema, domínio, caminho; sem barra no fim) e confira `google_redirect_uri` |
| `access_denied` / "app não verificado ou em teste" | App em "Testando" e o e-mail não está em Usuários de teste | Adicione o e-mail, ou publique o app (passo 7) |
| `invalid_client` | ID ou chave errados | Recopie do console; veja se não ficaram espaços |
| Tela do site: "Não consegui concluir a entrada" | O PHP não conseguiu falar com o Google (certificados, `curl`, firewall) | Veja `TUTOR_CA_BUNDLE` e o registro de erros do PHP |

## Segurança, em resumo
- O ID pode aparecer na URL de login; a **chave secreta nunca**: fica só no servidor (`config.local.php` ou ambiente) e o Git ignora o arquivo.
- Não compartilhe a chave por chat ou e-mail. Se vazar, crie uma nova chave no console e apague a antiga.
- O site guarda só nome, e-mail, identificador Google e progresso; veja `/privacidade.php`.
