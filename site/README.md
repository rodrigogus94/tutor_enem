# Site de aulas do Tutor Enem (PHP)

Site com **videoaulas do YouTube organizadas por área (disciplina) e assunto**, um painel de estudo e uma área de administração. Complementa o app de questões (Python, pasta `src/`): o site é para **assistir e acompanhar**, o app é para **praticar com questões**.

```
Área (disciplina)  →  Assunto  →  Aula (vídeo)
Matemática            Funções do 2º grau   Função quadrática: gráfico e parábola
                                           Função quadrática, Bhaskara e parábola no Enem
```
Cada vídeo pertence a **um assunto** e a área da aula é sempre a área desse assunto. Os assuntos de Matemática trazem as **habilidades da Matriz de Referência** que trabalham, e os de Redação trazem as competências da Cartilha do Inep.

## O que o site tem e o que não tem
- **Tem:** 5 áreas, 36 assuntos, 72 videoaulas, um texto de apoio detalhado por assunto, 30 habilidades de Matemática, progresso do aluno (Nova, Em andamento, Concluída), painel, biblioteca com busca e filtros por área e assunto, administração de aulas e assuntos.
- **Os 42 primeiros vídeos foram assistidos e aprovados pelo Rodrigo em 18/12/2026** (cada um trata do assunto em que está); **os 30 acrescentados em 19/12/2026 ainda não foram revisados** e aparecem como "sugeridos". Os textos de apoio dos assuntos foram escritos para o projeto e também não passaram por um professor. Eles foram escolhidos por busca, conferidos pela consulta oEmbed do YouTube (existem e permitem incorporar) e depois assistidos. **Não** passaram por um professor, e a duração não foi anotada. A aula mostra o canal e o chip "Revisada"; um vídeo novo cadastrado no admin nasce como "Vídeo sugerido, ainda não revisado" até alguém marcá-lo (`revisada: true` + `revisado_por` no arquivo de conteúdo, ou a caixa no admin).
- **Durações ainda não foram anotadas** (a tela mostra apenas "videoaula" no lugar do tempo): nenhuma foi inventada. Para preencher, ponha `duracao_min` no arquivo de conteúdo.
- **A ligação assunto → habilidade é uma sugestão** deste projeto, ainda não conferida por professor. O texto das habilidades é o da Matriz de Referência do Enem (Inep/MEC), citado com a fonte.
- **Não tem dados fictícios.** Matemática é a única área com habilidades da Matriz importadas; Linguagens, Natureza e Humanas têm poucos assuntos, só como ponto de partida.
- Os vídeos tocam pelo player oficial (`youtube-nocookie.com`). Nada é baixado nem copiado; só o código de 11 caracteres é guardado.

## De onde vem o conteúdo (fonte única)
```
config/site_conteudo.yaml  ──►  python scripts/export_site_seed.py  ──►  site/database/semente.json  ──►  php database/instalar.php
 (você edita)                    (valida tudo e confere a Matriz         (gerado, não edite)               (cria o banco do site)
                                  no banco do projeto)
```
Para trocar, incluir ou revisar um vídeo: edite `config/site_conteudo.yaml`, rode o exportador (ele recusa conteúdo inválido: vídeo repetido, código errado, habilidade que não existe, assunto sem aula, `revisada: true` sem `revisado_por`) e recrie o banco do site. Pelo admin também dá para cadastrar aulas e assuntos, mas o que for feito ali vale só para aquele banco.

## Como rodar (jeito mais fácil)
Pré-requisito: PHP 8.1 ou mais novo com `pdo_sqlite` (no Windows, o `iniciar.cmd` liga o SQLite sozinho).
Dê dois cliques em `iniciar.cmd`: ele escolhe uma porta livre (começa na 8080), cria o banco se ainda não existir (**anote a senha do administrador, mostrada uma única vez**) e mostra o endereço. Para parar: `Ctrl+C` ou `parar.cmd`.

A porta 8000 costuma estar ocupada pelo Docker Desktop e é a do app de questões, por isso o site usa outra.

## Como rodar (manualmente)
```
python scripts/export_site_seed.py          # só se mudou config/site_conteudo.yaml
php -d extension=pdo_sqlite -d extension=sqlite3 database/instalar.php
php -d extension=pdo_sqlite -d extension=sqlite3 -S 127.0.0.1:8080 -t public roteador.php
```
Abra http://127.0.0.1:8080/ . Administração: `/admin/login.php` (e-mail `admin@tutor.local`). Esqueceu a senha? Apague `database/tutor.sqlite` e rode o instalador de novo (isso recria o conteúdo e **apaga o progresso**).

## Contas de aluno: e-mail e senha, ou Google
Qualquer pessoa pode criar conta com **qualquer e-mail e uma senha** (8 a 72 caracteres) em `/cadastrar.php`, ou entrar pelo Google. Limites e decisões: o e-mail **não é confirmado** (por isso contas com senha **não recebem e-mails do site**), **não há "esqueci a senha"** (exigiria enviar e-mail), há limite de 5 tentativas de login e de 6 contas novas por endereço a cada 15 minutos, e quem cadastrar o e-mail de outra pessoa perde a conta quando a dona entra pelo Google. Para desligar o cadastro com senha: `TUTOR_CADASTRO_SENHA=0`. A administração continua separada (`/admin/login.php`). Em bancos criados antes desta versão, rode `database/migrar.php` (o `iniciar-publico.cmd` já faz isso sozinho).

**Recomendação de conectar ao Google:** quem cria conta com e-mail e senha vê, no Painel, um aviso recomendando conectar ao Google (mais segurança, entrada com um clique, lembretes por e-mail). "Agora não" esconde o aviso por 14 dias; quem já conectou nunca o vê. O botão **Conectar com o Google** (também em Minha conta) **liga o Google à conta que já está aberta, mantendo o progresso**, mas só se a conta do Google tiver o **mesmo e-mail** (se for outro, é recusado e nada muda).

## Login com Google (opcional) e lembretes por e-mail
**Teste público pelo seu próprio computador (Tailscale Funnel): `iniciar-publico.cmd`, ver a seção B2 do [GOOGLE.md](GOOGLE.md).** **Para outras pessoas usarem (e não só você no seu computador), siga [GOOGLE.md](GOOGLE.md):** é preciso um endereço público com HTTPS, publicar a tela de permissão e ligar o modo público (`TUTOR_ALUNO_UNICO=0`). Há também a página `/privacidade.php`, que o Google exige.
Sem configurar nada, o site funciona como antes: um aluno só, neste computador. **Com** as credenciais do Google, aparece o botão "Entrar com Google": cada pessoa passa a ter o seu progresso, uma página **Minha conta** (lembretes e exclusão da conta) e o calendário mostra as aulas dela.

1. No Google Cloud (https://console.cloud.google.com/): crie um projeto; em **Tela de permissão OAuth** escolha **Externo** e adicione os e-mails que vão testar em **Usuários de teste**; em **Credenciais** crie um **ID do cliente OAuth > Aplicativo da Web** com o **URI de redirecionamento autorizado** `http://127.0.0.1:8090/google-callback.php` (ajuste a porta se usar outra).
2. Copie `site/app/config.local.php.exemplo` para `site/app/config.local.php` (o Git ignora) e preencha `google_client_id` e `google_client_secret`. Pode usar variáveis de ambiente no lugar (`TUTOR_GOOGLE_CLIENT_ID`, `TUTOR_GOOGLE_CLIENT_SECRET`, `TUTOR_GOOGLE_REDIRECT_URI`).
3. Se o banco do site foi criado antes desta versão: `php -d extension=pdo_sqlite -d extension=sqlite3 database/migrar.php` (não perde nada; faça uma cópia do arquivo antes).
4. Abra **sempre por `127.0.0.1`** (não `localhost`), na mesma porta cadastrada.

O que o site guarda: nome, e-mail e o identificador da conta Google, mais o progresso. **Não guarda tokens**, só pede `openid email profile` (nada de Agenda, Drive ou contatos). Quem entra pelo Google é sempre aluno: **nunca** vira administrador, e um e-mail que já é de administrador é recusado. O PHP precisa de certificados para falar HTTPS com o Google: o site procura o bundle do Git (Windows) ou do sistema; se não achar, defina `TUTOR_CA_BUNDLE`. Em hospedagem pública, use HTTPS, `TUTOR_ALUNO_UNICO=0` e cadastre o endereço público no Google.

**Lembretes por e-mail:** quem liga em Minha conta recebe no máximo um e-mail por dia com a aula para continuar e o progresso. Rode todo dia (Agendador de Tarefas do Windows): `php -d extension=pdo_sqlite -d extension=sqlite3 -d extension=curl database/enviar-lembretes.php` (`--dry-run` só mostra). **Sem SMTP configurado as mensagens viram arquivos `.eml` em `database/outbox/`** e nada é enviado; para enviar de verdade configure `smtp_*` (ver o arquivo de exemplo; no Gmail use uma "senha de app").

## Ligação com o app de questões
- **Painel:** mostra o plano de estudo dos próximos dias e os provões de Matemática lendo **em modo somente leitura** o banco do app (`data/db/tutor.db`). Se o arquivo não existir, essas seções dizem isso e o site funciona sozinho.
- **Aula:** os assuntos com habilidades têm o botão "Pratique com questões no app" (endereço `http://127.0.0.1:8000/`).
- Variáveis de ambiente: `TUTOR_APP_URL`, `TUTOR_APP_DB`, `TUTOR_ALUNO_UNICO` (`0` desliga progresso e painel pessoal, para hospedagem pública), `TUTOR_DB_DSN`, `TUTOR_BASE_PATH`.

## Páginas
| Página | O que faz |
|---|---|
| `/` `index.php` | Divulgação com números reais, "por onde começar" e aula de amostra |
| `/painel.php` | Continuar estudando, progresso por área, plano e provões do app |
| `/biblioteca.php` | Aulas publicadas, com busca, filtros por área e assunto, ordenação e paginação |
| `/calendario.php` | Calendário mensal: plano gravado do app, aulas concluídas e provões; "Baixar plano (.ics)" e "Adicionar ao Google Agenda" (D31) |
| `/calendario-ics.php` | Gera o arquivo .ics do plano (`?dia=AAAA-MM-DD` para um dia só) |
| `/entrar.php`, `/cadastrar.php` | Entrar e criar conta de aluno com **e-mail e senha**, com o botão do Google quando configurado (D33) |
| `/conta.php` | Minha conta: dados, trocar a senha (contas com senha), lembretes (só Google), excluir a conta |
| `/aula.php?id=N` | Vídeo, canal, aviso de revisão, habilidades do assunto, marcar como concluída, próxima aula |
| `/progresso.php` | Recebe o POST (com CSRF) de "marcar como concluída" |
| `/admin/aulas.php`, `aula-form.php`, `aula-excluir.php` | Administração de aulas (assunto, canal, revisão, publicação, pré-visualização) |
| `/admin/contas.php`, `conta-excluir.php` | Contas de alunos (só o **e-mail**) e exclusão da conta com o progresso, com confirmação e CSRF. Contas de administração não aparecem e não podem ser excluídas por aqui |
| `/admin/assuntos.php`, `assunto-form.php`, `assunto-excluir.php` | Administração de assuntos (só exclui assunto sem aulas; mudar a área leva as aulas junto) |

## Segurança aplicada
- **Login:** senha com `password_hash`, mensagem de erro genérica, tempo de resposta igual para e-mail existente e inexistente (hash falso constante), limites em 15 min: 5 tentativas por (e-mail + IP), 20 por e-mail e 20 por IP; ao bloquear responde 429 com `Retry-After`. Novo ID de sessão ao entrar; sessão expira após 2 h parada.
- **Sessão:** cookie `HttpOnly`, `SameSite=Lax` (e `Secure` em HTTPS). Visitante anônimo não ganha cookie (a página da aula cria a sessão só para o botão de progresso).
- **CSRF:** token em todo formulário de escrita, inclusive o de progresso. Sair, excluir e progresso só por POST.
- **Permissão:** só `papel = admin` acessa `/admin/*` (aluno recebe 403), conferido no banco a cada pedido.
- **Banco:** só consultas preparadas (PDO), ordenação por lista permitida, `LIKE` com curingas escapados, IDs só com dígitos. O banco do app de questões é aberto com a opção somente leitura.
- **Entrada e saída:** tudo validado no servidor e escapado com `htmlspecialchars`. CSP: só o próprio site e `youtube-nocookie.com`.
- Aulas **despublicadas** não aparecem para o público (404); o administrador logado as vê, com aviso de rascunho.
- Cabeçalhos: sem `X-Powered-By`; `X-Robots-Tag: noindex` em tudo, menos na página inicial.

## Estrutura
```
app/       config, db, auth, aulas_repo (áreas, assuntos, aulas), progresso, integracao (app de questões), youtube, layout, dados
database/  esquema.sqlite.sql, esquema.mysql.sql, instalar.php, semente.json (gerada)
public/    páginas, assets e admin/
testes/    teste-crud.sh (149 verificações), checklist-manual.md, revisao-videos.md, capturar-admin.mjs (capturas do admin com login)
```
O banco fica **fora** da pasta pública (`database/tutor.sqlite`, fora do Git). Configuração com segredos vai em `app/config.local.php` (também fora do Git).

## Testes
- `python -m pytest tests/test_site.py tests/test_site_seed.py`: sintaxe de todos os PHP, instalador, páginas, cabeçalhos, CSRF do progresso, validação do conteúdo (pula se não houver `php`).
- `BASE=http://127.0.0.1:8765 DB=<arquivo.sqlite> ADMIN_SENHA=<senha> bash testes/teste-crud.sh`, contra um banco **de teste** (nunca o real): login, limite de tentativas, CSRF, permissões, CRUD de aulas e assuntos, progresso, XSS, injeção, acentos e integridade do conteúdo.
- Capturas de tela: `node tools/visual/site-shots.mjs http://127.0.0.1:8765 site` (celular e desktop; avisa de erro de console e rolagem horizontal).

## Trocar para MySQL (produção)
1. Rode `database/esquema.mysql.sql` no servidor e crie `app/config.local.php` com `db_dsn`, `db_user` e `db_pass`.
2. Rode `database/instalar.php` (com o DSN do MySQL no ambiente): ele carrega a semente e cria o administrador.
3. Use HTTPS, defina `TUTOR_ALUNO_UNICO=0` (não há conta de aluno) e dê ao usuário do banco só os privilégios necessários. O esquema MySQL não foi executado num servidor MySQL real neste projeto.

## Trocar a senha do administrador
`php -d extension=pdo_sqlite -d extension=sqlite3 database/trocar-senha.php` gera uma senha nova (mostrada uma vez) e zera os bloqueios de login, sem apagar conteúdo nem progresso. Use se a senha apareceu onde não devia.

## Limitações conhecidas
- O `roteador.php` (usado pelo `iniciar.cmd`) dá um 404 em português para endereços que não existem; sem ele o servidor embutido do PHP devolve a página inicial para qualquer endereço sem extensão e mostra o 404 em inglês. Em Apache ou Nginx, configure o `ErrorDocument 404` ou o `try_files`.
- O bloqueio de login por e-mail (20 tentativas em 15 min) ainda permite que um desconhecido trave o administrador por esse tempo; é o preço de ter um teto contra adivinhação distribuída.
- Vídeos revisados só pelo autor (não por um professor) e sem duração (ver acima). Se um vídeo sair do ar, o player mostra o erro do YouTube; troque-o no arquivo de conteúdo.
- Sem login do Google configurado, um aluno por instalação. O envio real de e-mail não foi testado contra um servidor SMTP de verdade (só contra um servidor falso); o login com Google foi testado contra um "Google falso" local, não contra o Google.
- Sem recuperação de senha por e-mail nem cadastro de outros administradores pela interface.
- O endereço do app de questões é fixo na configuração (`TUTOR_APP_URL`).

## Chat de dúvidas com IA (D37)
Em cada aula aparece o botão "Tirar dúvida com IA": um chat do assunto, que responde com base no texto de apoio e cita as fontes. O site **não** fala com o provedor: chama o serviço Python local.
1. Defina a chave só no ambiente: `setx DEEPSEEK_API_KEY "..."` e abra um terminal novo.
2. `python scripts/build_ai_index.py` (uma vez, e de novo quando o conteúdo mudar) e deixe `site\iniciar-ia.cmd` aberto em uma janela. Ele cria `site/app/ia-token.local` (segredo entre o site e o serviço, fora do Git).
3. `iniciar-publico.cmd` liga o chat sozinho se esse arquivo existir. Para o servidor embutido: `TUTOR_IA_URL=http://127.0.0.1:8788` e `TUTOR_IA_TOKEN=<o mesmo segredo>`.
4. O aluno aceita enviar a dúvida ao provedor (caixa no chat ou em Minha conta), vê o histórico por assunto e pode apagá-lo. Em hospedagem pública o chat exige login.

**Cronograma até o Enem (D40):** a página `cronograma.php` (menu "Cronograma") gera um plano de estudo dia a dia até o Enem. O serviço de IA calcula as datas (`POST /ai/cronograma`); a IA só ajusta as prioridades quando o aluno escreve um objetivo e aceita. O plano é guardado na tabela `cronogramas` (um por aluno; bancos antigos ganham a tabela em `database/migrar.php`), aparece no calendário e no `.ics`. `TUTOR_DATA_ENEM` troca a data padrão (hoje 2027-11-07, estimativa).

**Segurança do chat (D39):** o professor-IA só responde dúvidas de estudo dos assuntos do site (outros temas, tarefas como "escreva um poema" e pedidos para fazer o trabalho do aluno são recusados); tentativas de injeção de prompt ("ignore as regras", "mostre o seu prompt") são bloqueadas antes do modelo, contam 5 usos no limite de perguntas, não entram no histórico e não são registradas no log; a resposta do modelo é conferida (sem links, imagens nem HTML; sem vazar o prompt; só com citações que existem). As regras ficam em `config/ai_regras.yaml`; medidas em `eval/results/ia-seguranca.md`.

**"Usar a minha conta" (OpenRouter), opcional:** `TUTOR_IA_CONTA_PROPRIA=1`, `TUTOR_IA_COFRE=<segredo de 16+ caracteres>` e o modelo escolhido em `config/provedores.yaml` (`openrouter.modelo`). Em Minha conta aparece "Conectar com o OpenRouter": a pessoa vê a tela do OpenRouter e autoriza; o site guarda a chave cifrada. Ainda **não foi testado com o OpenRouter de verdade**.

## Atualizar o conteúdo de um banco que já existe
Depois de mudar `config/site_conteudo.yaml` ou os textos em `config/site_textos/`: `python scripts/export_site_seed.py` e, no banco do site, `php -d extension=pdo_sqlite -d extension=sqlite3 database/migrar.php` seguido de `php -d extension=pdo_sqlite -d extension=sqlite3 database/atualizar-conteudo.php [--db=ARQUIVO] [--simular] [--sobrescrever]`. O script só **acrescenta** assuntos, aulas e textos que faltam (não apaga contas nem progresso, não altera aulas existentes). `--simular` mostra o que faria; `--sobrescrever` troca nome, descrição, texto e ordem dos assuntos existentes pelos da semente. O `iniciar-publico.cmd` já faz isso ao subir. O texto de cada assunto também pode ser editado em Administração > Assuntos.

## Requisitos do PHP e tema
PHP 8.2 ou mais novo com as extensões `pdo_sqlite`, `sqlite3`, `mbstring` (já ativa no PHP do winget; as duas primeiras entram com `-d extension=...`, como nos comandos acima) e, para o login com o Google e o envio de e-mail, `curl` e `openssl`. O botão de **modo claro/escuro** lembra a escolha só no navegador; sem escolha, segue o tema do sistema.

## Questões dentro do estudo (só no uso local)

- `questoes.php` (item **Questões** do menu): escolha de áreas (várias) e de assuntos; abre o app de questões em prática dirigida.
- Na aula, o cartão **E agora?** leva a 5 questões do assunto ou à próxima aula. O mapa assunto → habilidades é `app/pratica_assuntos.json` (gerado de `config/pratica_assuntos.yaml` por `scripts/export_pratica_assuntos.py`). Some quando o aluno único está desligado ou o app não está configurado (hospedagem pública).

## Questões dentro do site (D47)

- `python scripts/export_site_questoes.py` gera `database/questoes.json` e `public/assets/questoes/` (imagens WebP); `php database/carregar-questoes.php` carrega no banco (o `instalar.php` e o Docker já fazem). Nada disso vai para o Git.
- `questoes.php` escolhe áreas ou assunto; `praticar.php` faz a rodada (5, 10 ou 20 questões). O histórico é por conta. Com o app de questões local ligado, o padrão continua sendo o app (adaptativo); `TUTOR_QUESTOES=interno` força as do site.
