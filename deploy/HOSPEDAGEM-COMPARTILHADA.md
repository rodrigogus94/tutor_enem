# Colocar o site numa hospedagem compartilhada (PHP + painel)

Serve para uma hospedagem comum (cPanel, hPanel, Plesk ou parecida): você sobe os arquivos pelo **Gerenciador de arquivos** ou por **FTP** e o site funciona com **PHP e SQLite**. Não precisa de Docker, de SSH nem de MySQL.

**O que funciona nela:** aulas, textos de apoio, biblioteca, contas (e-mail e senha, e Google se você configurar), progresso, calendário, cronograma com datas calculadas, painel de administração e **as questões do Enem com as imagens dentro do próprio site** (praticar por área ou por assunto, histórico por conta; D47).
**O que não funciona nela:** o chat de dúvidas e o cronograma ajustado por IA (precisam do serviço de IA em Python) e o app de questões adaptativo (esse continua só local; as questões do site, não). Sem a IA, esses botões não aparecem e o resto não muda. O chat e o cronograma com IA podem ser ligados de graça, mantendo a IA no seu computador: passo 11. O app de questões continua só local.

## Antes de começar (5 minutos)

1. Um **domínio ou subdomínio** que a hospedagem aceite (ex.: `estudo.seudominio.com.br`). Para o login do Google e para o cookie seguro, o endereço precisa ser **https**.
2. PHP **8.2 ou mais** disponível no painel (seção "Selecionar versão do PHP" / "Configuração do PHP"), com as extensões `pdo_sqlite`, `sqlite3`, `mbstring`, `curl`, `openssl`. A página de conferência do passo 5 mostra o que falta.
3. Neste computador: o `php` instalado (só para criar o banco; a mesma versão que o projeto já usa).

## Atalho para a Hostinger (hPanel)

Os nomes dos menus mudam um pouco entre planos; se algum não bater, procure pelo parecido.

1. **Avançado > Configuração do PHP:** escolha **PHP 8.2 ou 8.3** e, na aba de extensões, confira `pdo_sqlite`, `sqlite3`, `mbstring`, `curl`, `openssl`.
2. **Arquivos > Gerenciador de arquivos:** abra `public_html`, envie o `tutor-enem-hospedagem.zip` e extraia ali. Fica `public_html/tutor-enem/` (com `app`, `database`, `public`). Apague o zip.
3. **Domínios > Subdomínios:** crie `estudo` (ou o nome que quiser) e, em "pasta personalizada", use `tutor-enem/public` (relativa a `public_html`). O endereço do site passa a ser `https://estudo.seudominio.com.br`; use esse mesmo nome no `--dominio` do passo 1.
4. **Segurança > SSL:** confira que o subdomínio tem o certificado ativo (na Hostinger costuma ser automático; pode levar alguns minutos).
5. Siga do passo 5 do guia (página de conferência) em diante. Como a pasta `tutor-enem` fica dentro de `public_html`, teste o passo 6 **também pelo domínio principal**: `https://seudominio.com.br/tutor-enem/database/tutor.sqlite` e `.../tutor-enem/app/config.php` precisam dar 403 ou 404 (o `.htaccess` do pacote faz isso; a Hostinger usa LiteSpeed, que o respeita).
6. **Avançado > Tarefas Cron** (lembretes) e **E-mails** (caixa SMTP: servidor `smtp.hostinger.com`, porta 465 com `tls` ou 587 com `starttls`) só se for usar o passo 9. SSH só existe em alguns planos; o guia não depende dele.

## Passo a passo (genérico)

### 1. Gerar o pacote (neste computador)

Antes, uma vez (e sempre que o banco de questões mudar): `python scripts/export_site_questoes.py`. Ele cria a lista de questões (`site/database/questoes.json`) e as imagens (`site/public/assets/questoes/`, em WebP, ~55 MB); nenhum dos dois vai para o Git.

```
python scripts/empacotar_hospedagem.py --email-admin SEU@EMAIL --dominio estudo.seudominio.com.br
```

Ele cria `dist/tutor-enem-hospedagem.zip`, com o banco já criado e o administrador, e **mostra a senha do administrador uma vez** (anote). Nada é enviado a lugar nenhum. O zip contém só o site, sem testes, sem chaves e sem o seu banco local.

### 2. Criar o subdomínio apontando para a pasta `public`

No painel: **Domínios > Subdomínios** (ou "Criar subdomínio"). Em "Raiz do documento" use `.../tutor-enem/public` (por exemplo, `estudo/tutor-enem/public`). É o melhor jeito: `app/` e `database/` ficam **fora** do que a internet enxerga.
Se o painel não deixar escolher a pasta, deixe a padrão (`public_html`) e siga adiante: o `.htaccess` do pacote redireciona para `public/` e bloqueia `app/` e `database/` (só em servidor Apache; confira no passo 6).

### 3. Ativar o HTTPS

**SSL/TLS** (ou "Let's Encrypt" / "SSL gratuito") > emita o certificado do subdomínio. Espere uns minutos e abra `https://estudo.seudominio.com.br`. Ainda dará erro de arquivo faltando; é normal.

### 4. Enviar o pacote

**Gerenciador de arquivos** > vá à pasta pai da raiz do documento (a que contém `estudo/`) > **Enviar** o `tutor-enem-hospedagem.zip` > clique com o botão direito > **Extrair**. Deve aparecer `tutor-enem/` com `app`, `database`, `public`. Apague o zip do servidor depois. **Questões do Enem:** se existir o arquivo `tutor-enem-questoes.zip` (cerca de 55 MB, as imagens das questões), envie e extraia **na mesma pasta pai**, por cima: ele cria `tutor-enem/public/assets/questoes/`. Sem ele o site funciona, mas as questões aparecem sem imagem. (Por FTP: extraia o zip aqui e envie a pasta `tutor-enem` inteira, em modo binário.)

### 5. Conferir o PHP

Abra `https://estudo.seudominio.com.br/verificar-XXXXXXXX.php` (o nome com os caracteres aleatórios aparece no fim da saída do passo 1). Ele diz a versão do PHP, as extensões e se a pasta `database` é gravável. Corrija o que estiver `[FALTA]` pelo painel (versão do PHP e extensões). Se a pasta não for gravável, dê permissão **755** ou **775** à pasta `database` e **664** ao arquivo `database/tutor.sqlite`. **Depois apague esse arquivo.**

### 6. Conferir que o que é privado está fechado

Estes endereços devem dar **erro 403 ou 404** (se baixarem algo, pare e veja o passo 2):
- `https://estudo.seudominio.com.br/database/tutor.sqlite`
- `https://estudo.seudominio.com.br/app/config.php`
- `https://estudo.seudominio.com.br/database/esquema.sqlite.sql`

### 7. Entrar como administrador

`https://estudo.seudominio.com.br/admin/login.php` com o e-mail e a senha do passo 1. Troque a senha pela página **Minha conta** (ou, com SSH, `php database/trocar-senha.php`). Abra a página inicial, uma aula e o painel para ver se tudo carrega.

### 8. Login com Google (opcional)

Siga `site/GOOGLE.md`, usando como "URI de redirecionamento autorizado" exatamente `https://estudo.seudominio.com.br/google-callback.php` (o pacote já o põe no `config.local.php`). Depois edite `tutor-enem/app/config.local.php` no Gerenciador de arquivos e preencha `google_client_id` e `google_client_secret`. **A chave secreta só fica nesse arquivo**, nunca no chat nem em repositório.

### 9. E-mails de lembrete (opcional)

No mesmo `config.local.php`, descomente e preencha as linhas `smtp_*` com os dados da caixa de e-mail criada no painel (servidor `mail.seudominio.com.br`, porta 587, `starttls`). Para enviar os lembretes todo dia, crie uma **tarefa Cron** (painel > Cron Jobs) às 8h: `/usr/local/bin/php /home/USUARIO/estudo/tutor-enem/database/enviar-lembretes.php`. Sem isso, o site funciona do mesmo jeito.

### 10. Backup e atualização

- **Backup:** baixe `database/tutor.sqlite` (contém as contas e o progresso) toda semana, ou ligue o backup automático da hospedagem. É dado pessoal: guarde em lugar privado.
- **Atualizar o conteúdo** (aulas e textos novos) sem apagar as contas: gere um pacote novo e envie **só** as pastas `app/` e `public/` (não sobrescreva `database/tutor.sqlite` nem `app/config.local.php`); depois, com SSH ou Cron único, rode `php database/migrar.php` e `php database/atualizar-conteudo.php`.

### 11. Ligar o chat de IA, sem pagar nada a mais (opcional)

A hospedagem compartilhada não roda Python, então o serviço de IA continua **no seu computador** (o mesmo Docker de `deploy/README.md`, com o Tailscale). A hospedagem só faz uma chamada de internet até ele. Custo extra: zero, mas o chat só responde **com o seu computador ligado e o Docker aberto**; fora disso o site continua funcionando e o chat avisa que a IA está fora do ar.

1. No `deploy/.env` deste computador: `TUTOR_ACESSO=publico-ia` (e `TUTOR_AI_TOKEN` com 32 caracteres ou mais, que você já tem). Isso usa `deploy/tailscale/serve-publico-ia.json`, que, além do site, publica **só** o caminho `/ai/` do serviço de IA.
2. Reinicie: `iniciar-tudo.cmd` (ou `docker compose -f deploy/docker-compose.yml up -d`).
3. Teste de fora (do celular, sem Wi-Fi de casa): abra `https://tutor-enem.<sua-rede>.ts.net/ai/estado`. O certo é **401 "não autorizado"**. Se aparecer 404, o prefixo `/ai` está sendo cortado: me avise, é um ajuste de uma linha.
4. Na hospedagem, em `tutor-enem/app/config.local.php`:
   ```
   'ia_url'   => 'https://tutor-enem.<sua-rede>.ts.net',
   'ia_token' => 'O-MESMO-TUTOR_AI_TOKEN-DO-deploy/.env',
   ```
   O token só fica nesses dois arquivos. Nunca no chat nem no Git. Abra uma aula logado: o chat aparece.
5. A chave do DeepSeek continua só no computador (no `deploy/.env`); a hospedagem nunca a vê. Os limites por pessoa (20 perguntas por 15 minutos, 30 respostas pagas por dia) são aplicados pelo site na hospedagem, e o teto global de US$ 2 por dia, pelo serviço de IA.

**O que isso expõe:** o serviço de IA passa a ter um endereço público, protegido pelo token (sem ele, 401). Quem descobrir o token gasta a sua chave até o teto de US$ 2 por dia. Por isso: token longo e aleatório, nunca reaproveitado, e troque-o se suspeitar de vazamento (altere nos dois lugares).

**Se o computador for ficar desligado muito tempo:** o mesmo Docker roda num servidor Linux 24 h (outra máquina sua ou uma VPS); isso já é pago e não está no escopo "grátis".

## Se algo der errado

| Sintoma | Causa provável |
|---|---|
| Erro 500 | Versão do PHP menor que 8.2 ou extensão faltando (passo 5) |
| "Não foi possível abrir o banco" | Permissão da pasta `database` (passo 5) |
| Entra e cai fora logo | HTTPS não ativo, mas `forcar_https` ligado (passo 3), ou hora do servidor errada |
| Google "redirect_uri_mismatch" | O endereço no Google não é idêntico ao do `config.local.php` (passo 8) |
| `/database/tutor.sqlite` baixa | O domínio aponta para a pasta errada (passo 2) |

## O que eu não verifiquei

O pacote foi montado e testado **aqui**, mas nunca rodou numa hospedagem real: o comportamento do `.htaccess` (quando o domínio não aponta para `public/`), as permissões de pasta e o Nginx variam por provedor. Por isso o passo 6 existe: ele é o teste que vale.
