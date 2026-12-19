# Checklist pendente do site de aulas

O que ficou faltando depois da primeira rodada de testes (seções 1 a 10 do [checklist-manual.md](checklist-manual.md) já foram feitas). Marque `[x]` ao concluir e anote o que achar estranho.

Site: http://127.0.0.1:8090/ · Admin: http://127.0.0.1:8090/admin/login.php · App de questões (modo normal): http://127.0.0.1:8000/

## A. Reteste das correções (10 a 15 min)
- [ ] Biblioteca: clique em **Duração** no cabeçalho (antes dava erro 500). Ordene também por Aula, Assunto e Área, nos dois sentidos.
- [ ] Biblioteca: busque `funcao`, `FUNÇÃO`, `cinematica`, `CINEMÁTICA`, `redacao`. Todas devem achar aulas.
- [ ] Biblioteca: abra `/biblioteca.php?area=xyz` e `/biblioteca.php?assunto=999`. Deve aparecer um aviso amarelo de filtro ignorado.
- [ ] Biblioteca: busque `zzzzzz`. Deve aparecer **uma** mensagem só de "nenhuma aula".
- [ ] Biblioteca no celular (360 a 390 px): o campo **Ordenar por** + **Sentido** + **Aplicar** ordena a lista.
- [ ] Home no celular: as âncoras (Áreas, Como funciona, Aula de amostra, Dúvidas) aparecem numa segunda linha do cabeçalho.
- [ ] Menu do celular: abra e aperte `Esc`; ele fecha.
- [ ] Aula **em andamento** (clique "Estou assistindo"): o botão "Voltar para Nova" desfaz. Depois deixe a aula como estava.
- [ ] Aula de **Matemática**: aparece "Pratique com questões no app" (com a nota de que o app cobre só Matemática). Aula de **Natureza, Humanas, Linguagens ou Redação**: o botão **não** aparece.
- [ ] Painel: aparece o aviso "Não há atividades planejadas para hoje: o plano do app começa em 19/12/2026". O provão aparece como "Diagnóstico", com "0 de 12 (12 em branco)". O painel mostra o plano **gravado** (começa em 19/12); a aba Plano do app calcula um novo a partir de hoje, então só vão bater depois de você clicar em "Gravar e recalcular" no app. Clique, recarregue o painel e compare.
- [ ] Admin > assuntos > Novo assunto: salve com o nome vazio. O erro deve ser só sobre o **nome** (nada sobre endereço).
- [ ] Admin: crie uma aula **sem** marcar Publicada, abra `/aula.php?id=<número dela>` logado (aparece o aviso "Rascunho") e depois numa janela anônima (dá 404). Apague a aula de teste.
- [ ] Login: erre a senha 5 vezes seguidas. A 6ª tentativa mostra "Muitas tentativas" (agora com status 429). Espere 15 min ou use outro e-mail.
- [ ] Troca de senha (a senha antiga passou pelo chat): rode `php -d extension=pdo_sqlite -d extension=sqlite3 site/database/trocar-senha.php`, anote a senha nova e entre com ela. A antiga deve parar de funcionar.

## B. O que o testador não conseguiu fazer (10 min)
- [ ] **Zoom de 200%** no navegador (`Ctrl` + `+`): início, biblioteca, aula e painel sem texto sobreposto nem corte.
- [ ] **Só com o teclado**, de ponta a ponta (`Tab`, `Shift+Tab`, `Enter`, `Esc`, setas nos campos de seleção): ir da página inicial até uma aula, marcar como concluída, voltar à biblioteca e filtrar. O foco deve estar sempre visível e nada deve ficar inalcançável.
- [ ] **Testes automáticos** (precisam do projeto aberto): `python -m pytest -q` (esperado: **412 passam**) e, com o servidor de teste, `bash site/testes/teste-crud.sh` (esperado: **149 ok, 0 falhas**; use sempre um banco de teste, nunca o real).

## C. Revisão dos vídeos (P26 feita para os 42 primeiros; **P31: faltam os 30 novos**, cerca de 15 a 20 min por assunto)
Para cada vídeo: assista (pelo menos o começo e o meio) e confira **(1)** se ensina o assunto em que está, **(2)** se o conteúdo está correto, **(3)** se serve para o Enem. Anote a duração em minutos. Marque a caixa só se os três critérios passarem; se reprovar, escreva o motivo ao lado e me avise para trocar.

Três vídeos trazem "Enem 2020" ou "Enem 2023" no título (resolução de prova por terceiros): confira se continuam adequados.

Quando aprovar um vídeo, em `config/site_conteudo.yaml` ponha `revisada: true`, `revisado_por: <seu nome>` e `duracao_min`. Depois rode `python scripts/export_site_seed.py` e recrie o banco do site (isso apaga o progresso) ou marque "Vídeo revisado por uma pessoa" no admin da aula. A tabela com mais colunas está em [revisao-videos.md](revisao-videos.md).

### Matemática

**Porcentagem e juros** (habilidades sugeridas: H3, H4. Confira também se a ligação faz sentido.)
- [ ] Porcentagem e juros: do zero ao avançado · _Professor Lucas Marques - Assimilando a Matemática_ · https://www.youtube.com/watch?v=elhxA-qB0-s · duração: ___ min · obs.:
- [ ] Porcentagem no Enem: questões resolvidas · _Escola de Números com Thyago Araujo_ · https://www.youtube.com/watch?v=HpKO7E2fqt0 · duração: ___ min · obs.:

**Razão, proporção e regra de três** (habilidades sugeridas: H15, H16, H17. Confira também se a ligação faz sentido.)
- [ ] Razão, proporção e regra de três · _Professor Victor Polillo - Matemática_ · https://www.youtube.com/watch?v=RjaV8XhZYJQ · duração: ___ min · obs.:
- [ ] Regra de três simples no Enem · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=5jvYGGhiLWg · duração: ___ min · obs.:

**Escalas e unidades de medida** (habilidades sugeridas: H10, H11, H12. Confira também se a ligação faz sentido.)
- [ ] Escalas: aulão completo · _Prof. Caio - Matemática do ENEM_ · https://www.youtube.com/watch?v=0MmJxvxjq7M · duração: ___ min · obs.:
- [ ] Transformações de unidades de medida · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=DJy93yz_wio · duração: ___ min · obs.:

**Funções do 1º grau** (habilidades sugeridas: H19, H20, H21. Confira também se a ligação faz sentido.)
- [ ] Função afim (1º grau): aulão · _Professor Ferretto | ENEM e Vestibulares_ · https://www.youtube.com/watch?v=hvuFvG24FdQ · duração: ___ min · obs.:
- [ ] Função afim no Enem: questões resolvidas · _Escola de Números com Thyago Araujo_ · https://www.youtube.com/watch?v=E5v4d0Q8pXU · duração: ___ min · obs.:

**Funções do 2º grau** (habilidades sugeridas: H19, H20, H21. Confira também se a ligação faz sentido.)
- [ ] Função quadrática: gráfico e parábola · _Professor Ferretto | ENEM e Vestibulares_ · https://www.youtube.com/watch?v=U9I1LFFcUkw · duração: ___ min · obs.:
- [ ] Função quadrática, Bhaskara e parábola no Enem · _Segue a Matemática_ · https://www.youtube.com/watch?v=ZZO9jwHdl40 · duração: ___ min · obs.:

**Progressões aritméticas e geométricas** (habilidades sugeridas: H2, H19. Confira também se a ligação faz sentido.)
- [ ] Progressões aritméticas e geométricas (PA e PG) · _Filadd Brasil_ · https://www.youtube.com/watch?v=oDuC3kY7hC8 · duração: ___ min · obs.:
- [ ] Progressão geométrica no Enem · _TV Oficina_ · https://www.youtube.com/watch?v=musTspI14_0 · duração: ___ min · obs.:

**Geometria plana: áreas e perímetros** (habilidades sugeridas: H7, H8, H12. Confira também se a ligação faz sentido.)
- [ ] Área e perímetro de figuras planas · _Matemática & CIA_ · https://www.youtube.com/watch?v=f2pzqgDgKQU · duração: ___ min · obs.:
- [ ] Áreas de figuras planas: questão do Enem · _Matemática com Rafa Jesus - Tá Lembrando?_ · https://www.youtube.com/watch?v=fxVgNES1CRY · duração: ___ min · obs.:

**Geometria espacial: prismas e cilindros** (habilidades sugeridas: H6, H7, H8, H12. Confira também se a ligação faz sentido.)
- [ ] Prismas e cilindros no Enem · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=KStpGtnPpps · duração: ___ min · obs.:
- [ ] Principais prismas · _Fique Tranquilo - Matemática com prof. Bruno_ · https://www.youtube.com/watch?v=VlpHM4Y1gvU · duração: ___ min · obs.:

**Análise combinatória** (habilidades sugeridas: H2. Confira também se a ligação faz sentido.)
- [ ] Princípio fundamental da contagem · _Aprendi Matemática_ · https://www.youtube.com/watch?v=0kayGI7ldQ8 · duração: ___ min · obs.:
- [ ] Princípio fundamental da contagem: questão do Enem · _Matemática com PH_ · https://www.youtube.com/watch?v=dxk5UVbRopc · duração: ___ min · obs.:

**Gráficos e tabelas** (habilidades sugeridas: H24, H25, H26. Confira também se a ligação faz sentido.)
- [ ] Dicas para questões com gráficos e tabelas · _Proenem - Enem 2027_ · https://www.youtube.com/watch?v=so_am2i9ZgU · duração: ___ min · obs.:
- [ ] Gráficos e tabelas (Competência 6 da Matriz) · _ENEM por Mateus Prado_ · https://www.youtube.com/watch?v=Rv9GPi5jF3o · duração: ___ min · obs.:

**Estatística: média, moda e mediana** (habilidades sugeridas: H27, H28. Confira também se a ligação faz sentido.)
- [ ] Média, moda e mediana: revisão · _Descomplica_ · https://www.youtube.com/watch?v=TBHsdCCXTuU · duração: ___ min · obs.:
- [ ] Média, moda e mediana no Enem · _Dicasdemat Sandro Curió_ · https://www.youtube.com/watch?v=X5BUC6Lc8gw · duração: ___ min · obs.:

**Probabilidade** (habilidades sugeridas: H28, H29. Confira também se a ligação faz sentido.)
- [ ] Probabilidade no Enem · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=0pUhSVQrIZo · duração: ___ min · obs.:
- [ ] Probabilidade: aula completa · _Fabrício Pessoa_ · https://www.youtube.com/watch?v=WjonxRW7EBI · duração: ___ min · obs.:

### Linguagens

**Interpretação de textos**
- [ ] Compreensão e interpretação de texto · _Professor Noslen_ · https://www.youtube.com/watch?v=XsN0e_xPyNI · duração: ___ min · obs.:
- [ ] Introdução à interpretação de texto · _MundoEdu ENEM_ · https://www.youtube.com/watch?v=R-mCZpm9iTI · duração: ___ min · obs.:

**Funções da linguagem**
- [ ] Funções da linguagem: resumo · _Descomplica_ · https://www.youtube.com/watch?v=WHTBn3Nc6O4 · duração: ___ min · obs.:
- [ ] Funções da linguagem: o que mais cai · _Professor Noslen_ · https://www.youtube.com/watch?v=0DsrlD3WQHM · duração: ___ min · obs.:

### Ciências da Natureza

**Cinemática: velocidade média**
- [ ] Velocidade média · _Me Salva! ENEM_ · https://www.youtube.com/watch?v=zIxf6sox_hg · duração: ___ min · obs.:
- [ ] Velocidade média: conceito e fórmulas · _Professor Edivan_ · https://www.youtube.com/watch?v=dJrTfWs7cN0 · duração: ___ min · obs.:

**Ecologia: cadeias alimentares**
- [ ] Ecologia: conceitos e cadeias alimentares · _BemnaBIO_ · https://www.youtube.com/watch?v=_p9O7WoVyhw · duração: ___ min · obs.:
- [ ] Cadeias e teias alimentares e relações ecológicas · _Professor Manoelzito_ · https://www.youtube.com/watch?v=PbhsV902j3M · duração: ___ min · obs.:

### Ciências Humanas

**Brasil: Primeira República (1889–1930)**
- [ ] Primeira República (1889–1930) · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=a-8YrDLncwM · duração: ___ min · obs.:
- [ ] República oligárquica e política do café com leite · _Não Perca a Cabeça_ · https://www.youtube.com/watch?v=LdW-PhTK6B0 · duração: ___ min · obs.:

**Urbanização e meio ambiente**
- [ ] Problemas ambientais urbanos · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=Ijxf5vvQgY4 · duração: ___ min · obs.:
- [ ] Urbanização · _areadoenem_ · https://www.youtube.com/watch?v=Dp0tVflXgUc · duração: ___ min · obs.:

### Redação

**As cinco competências da redação**
- [ ] As cinco competências da redação do Enem · _Toda Matéria_ · https://www.youtube.com/watch?v=TCdiXzPI8UI · duração: ___ min · obs.:
- [ ] Conhecendo a redação e as competências avaliadas · _ENEM em curso_ · https://www.youtube.com/watch?v=AuELWBKawuM · duração: ___ min · obs.:

**Estrutura do texto dissertativo-argumentativo**
- [ ] Estrutura do texto dissertativo-argumentativo · _Canal Futura_ · https://www.youtube.com/watch?v=ZkxleE1VPes · duração: ___ min · obs.:
- [ ] Estrutura do texto na redação nota 1000 · _Português de Sucesso_ · https://www.youtube.com/watch?v=uJwZgtCd1b8 · duração: ___ min · obs.:

**Proposta de intervenção**
- [ ] Proposta de intervenção · _Brasil Escola Oficial_ · https://www.youtube.com/watch?v=R3zrHPb0gC4 · duração: ___ min · obs.:
- [ ] Proposta de intervenção completa: Competência 5 · _Estadão_ · https://www.youtube.com/watch?v=zAYcJnpwSrw · duração: ___ min · obs.:

## D. Para fechar
- [ ] Me mandar a lista do que achou estranho (itens A, B e C).
- [ ] Limpar o que criou: aulas e assuntos de teste no admin e as marcações de progresso que não quiser manter.
- [ ] Fazer os commits (mensagens já entregues).

## E. Calendário (novo, 15 min)
Abra http://127.0.0.1:8090/calendario.php
- [ ] O menu lateral tem "Calendário". A grade mostra dezembro de 2026 (domingo a sábado), com o dia de hoje em destaque (círculo azul).
- [ ] O título do mês aparece certo ("Dezembro de 2026", sem maiúscula errada), e as setas "novembro" e "janeiro" mudam o mês. "Hoje" volta ao mês atual.
- [ ] Nos dias 19 a 25 aparecem as atividades do plano (uma etiqueta por habilidade, como "H3 · 4 q"), e a legenda explica as cores: Plano (azul), Revisão (amarelo), Aula (verde), Provão (escuro). O que já foi feito aparece riscado.
- [ ] Em 18/12 aparecem o **provão** (se você fez o diagnóstico hoje) e as **aulas que você concluiu** hoje.
- [ ] Clicar num dia abre os detalhes abaixo da grade (sábado 19/12: revisão do caderno de erros e uma linha por habilidade, com tempo e descrição). O dia clicado fica com a borda amarela.
- [ ] "Baixar este dia (.ics)" baixa um arquivo; abra-o no Google Agenda (Configurações > Importar) ou no Outlook e confira se virou um evento de dia inteiro com a lista.
- [ ] "Adicionar ao Google Agenda" abre o Google com o evento preenchido (título "Tutor Enem: estudo do dia", a data e a lista). **Só salve se quiser**: nada é enviado antes disso.
- [ ] "Baixar plano de estudo (.ics)" (no alto) baixa todos os dias com plano; importar no Google cria um evento por dia.
- [ ] Um dia sem nada mostra "Nada neste dia". Meses distantes e `?mes=lixo` não quebram a página.
- [ ] No **celular** (360 a 390 px): a grade fica compacta (número do dia e uma bolinha com a quantidade), sem rolagem horizontal, e os detalhes abrem abaixo ao tocar no dia.
- [ ] Teclado: `Tab` chega a cada dia; o foco é visível; `Enter` abre os detalhes.

## F. Questões como texto (protótipo local, 15 min)
Abra o arquivo **data/proto/amostra.html** no navegador (duplo clique; fica só no seu computador). Cada questão mostra a **imagem original** à esquerda e o **texto reconstruído** à direita.
- [ ] Nas 15 questões da amostra, o enunciado e as alternativas estão fiéis? Anote os números das que estiverem erradas. (Esperado: 2020:138, 139, 142, 156, 166, 2021:139, 2022:146, 160, 168, 2023:145 e 2025:140 e 175 boas; 2021:137 ruim, a tabela de bits.)
- [ ] Equações com fração aparecem como imagem do mesmo tamanho do texto, cada uma ao lado da sua letra.
- [ ] Expoentes (ex.: dm³ na 2020:150) e desigualdades (2020:139) estão certos.
- [ ] Nas questões com figura ou tabela, a figura está no lugar certo, inteira, sem texto solto em volta.
- [ ] Abra `data/proto/todas.html` (as 270) e role por uns 30 minutos de amostra: qual a sua impressão geral? Anote problemas por ano e número da questão.
- [ ] Decida (P27): quer que o app mostre o texto quando a questão não tiver alarme (85%) e a imagem nas demais?

## G. Login com Google (depois de criar as credenciais, 15 min)
Pré-requisito: `site/app/config.local.php` preenchido e o site aberto em **http://127.0.0.1:8090/** (não `localhost`).
- [ ] Aparece o botão **"Entrar com Google"** no cabeçalho (na página inicial e dentro do app). Antes de configurar, ele não aparece e `/google-entrar.php` mostra o aviso de que não está configurado.
- [ ] Ao clicar, abre a tela do Google pedindo só **nome, e-mail e foto de perfil** (nada de Agenda, Drive ou contatos). Se o app estiver em modo "Teste", só os e-mails cadastrados como usuários de teste entram.
- [ ] Depois de aceitar, você volta ao Painel com a mensagem "Você entrou como ...". O seu nome aparece no cabeçalho e leva a **Minha conta**.
- [ ] Marque uma aula como concluída: o painel e o calendário mostram a aula **para você**. Saia e entre de novo: o progresso continua.
- [ ] O progresso do **aluno local** (sem login) não mudou: saia e veja que as aulas concluídas de antes continuam como estavam.
- [ ] `/admin/aulas.php` logado só com o Google **não abre** (acesso negado): o Google nunca dá acesso de administrador.
- [ ] **Minha conta**: mostra nome, e-mail e quantas aulas você concluiu; o texto explica o que é guardado. Ligue "lembretes" e salve: ao recarregar, continua ligado.
- [ ] Gere um lembrete de teste: `php -d extension=pdo_sqlite -d extension=sqlite3 -d extension=curl site/database/enviar-lembretes.php --dry-run` mostra a mensagem. Sem `--dry-run`, o arquivo `.eml` aparece em `site/database/outbox/` (não é enviado, a menos que você configure o SMTP).
- [ ] **Excluir minha conta** (só marque se quiser mesmo): sem marcar a caixa, nada acontece; marcando, volta à página inicial e entrar de novo cria uma conta nova, sem o progresso antigo.
- [ ] **Administração > Gerenciar contas** (entre em `/admin/login.php` com a senha do administrador): lista só o **e-mail** de cada aluno que entrou pelo Google, sem nome nem outros dados; as contas de administração não aparecem.
- [ ] Clique em **Excluir** numa conta de teste: abre uma confirmação com o e-mail; "Cancelar" não apaga; confirmar apaga a conta e o progresso. A pessoa excluída é desconectada na hora e, se entrar de novo, começa do zero.
- [ ] Na conta do Google (https://myaccount.google.com/permissions), o "Tutor Enem" aparece com acesso só a nome e e-mail; dá para remover quando quiser.

## H. Entrar e criar conta com e-mail e senha (10 min)
- [ ] No cabeçalho aparece **Entrar** (e, dentro do app, **Entrar** e **Criar conta**). A página `/entrar.php` tem o botão **Entrar com o Google** e o formulário de e-mail e senha.
- [ ] **Criar conta** com um e-mail qualquer e uma senha de 8+ caracteres: volta ao Painel com "Conta criada". Em **Minha conta** aparece "Com e-mail e senha".
- [ ] Erros claros: e-mail inválido, senha curta, senhas diferentes, senha fácil (`12345678`), senha igual ao e-mail. Nada é criado quando há erro.
- [ ] Criar de novo com o **mesmo e-mail** dá uma mensagem genérica ("Não foi possível criar a conta com esse e-mail...") e não altera a conta que já existe.
- [ ] Sair e **entrar** com a senha certa funciona; com a errada mostra "E-mail ou senha incorretos."; depois de 5 erros mostra "Muitas tentativas".
- [ ] Conta com senha: **Minha conta** tem "Trocar a senha" (pede a senha atual) e **não** tem lembretes por e-mail (explica o motivo).
- [ ] O progresso é só seu: uma segunda conta (com senha ou Google) começa zerada.
- [ ] **Administração > Gerenciar contas** lista também as contas com senha (só o e-mail) e permite excluí-las.
- [ ] O administrador **não** entra pela página de aluno, e o aluno **não** entra em `/admin/login.php`.
- [ ] **Recomendação do Google:** logado numa conta de e-mail e senha, o Painel mostra "Recomendamos conectar a sua conta ao Google". **Agora não** esconde o aviso e ele não volta nas próximas visitas. Quem entra pelo Google não vê o aviso.
- [ ] **Conectar com o Google** (no aviso ou em Minha conta): o Google abre; ao voltar, aparece "A sua conta agora está conectada ao Google" e as aulas concluídas continuam lá. Se você usar uma conta do Google com **outro e-mail**, a conexão é recusada com a explicação e nada muda.

