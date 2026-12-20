# Diário do projeto

## 17/12/2026
- Fase 0 aprovada (v1.0). Plano 0.1 aprovado. Área inicial do MVP: **Matemática**.
- Fatia 1 executada: esqueleto, esquema SQLite, validador de fonte (testes primeiro), FONTES.md, DECISOES.md, README. 46 testes passando.
- Checagem de licença do Inep feita por leitura automatizada: páginas citam CC BY-ND 3.0; sem confirmação humana, sem Leia-me, sem links diretos de PDFs de provas. Decisão provisória D4: repositório guarda só metadados e links.
- Combinado: Rodrigo faz commit e push; o assistente entrega as mensagens de commit.
- Ponto de atenção: a Fatia 2 depende de baixar os PDFs (provas, gabarito e Matriz). Os links diretos das provas ainda não foram achados.

## 17/12/2026 (Fatia 2)
- Matriz baixada e lida: a ficha técnica (p. 4) permite reprodução citando a fonte. 30 habilidades de Matemática no banco.
- Links diretos de provas e gabaritos confirmados por HEAD (2023 a 2025). Enem 2023, 2º dia, caderno 5 baixado.
- Leitor de ZIP por faixas: só ~3 MB baixados do ZIP de 549 MB (ITENS_PROVA, Leia-me, dicionário).
- Importadas 44 questões de Matemática (2023). A tabela ITENS_PROVA fornece a habilidade oficial de cada uma e confirmou o gabarito (exceto a 177, anulada).
- Bug encontrado na conferência visual (não nos testes): páginas de coluna única e separadores verticais entravam nos recortes. Corrigido e coberto por teste.
- Achado sobre licença: o Leia-me 2023 não traz licença; só a Matriz tem permissão explícita. Pesquisa de licença fica para depois, autorizada pelo Rodrigo.
- Pendente do Rodrigo: preencher `config/prerequisitos_mt.yaml` (grafo de pré-requisitos, à mão) e conferir o rodapé de licença do portal do Inep.

## 17/12/2026 (Fatia 3)
- Motor construído com testes primeiro: Elo, BKT, SM-2, política, configuração validada, tutor em memória. 127 testes.
- Simulador de alunos e comparação com regra por nível. Primeira rodada mostrou o problema: com os valores do prompt, o BKT declarava domínio com 0% de precisão após 3 a 4 questões.
- Causa: o seletor mantém ~65% de acerto e o BKT ignora a dificuldade. Correção D9 (domínio = mínimo entre BKT e Elo). Calibração na semente 1, avaliação na 2026.
- Também medi a previsão em itens-sonda, porque o AUC nos itens servidos fica ~0,5 por construção.
- Resultado honesto: o motor é preciso nas declarações e prevê melhor, mas **não há evidência de que ensine mais rápido**, e no Brier empata com a regra por nível.
- Banco real: 44 itens para 30 habilidades. Importar mais anos virou requisito (A5, R6).

## 17/12/2026 (Fatia 4, parte 1)
- Importados 2020 a 2025: 265 questões (5 a 12 por habilidade). O importador foi generalizado: layout detectado por PDF, prova escolhida por gabarito e cor, títulos achados por linha, gabarito em branco tratado como anulada. Conferi imagens de vários anos.
- Camada de sessão pronta e testada, inclusive com a rede bloqueada. Rodei contra o banco real com um aluno simulado: encontrei que a escolha "menor domínio" prendia o aluno numa habilidade (8 de 30 cobertas). Corrigido (D13): 25 de 30.
- Achado para a agenda: com acerto baixo, as revisões vencidas ocupam ~70% dos passos.
- Pendência nova do Rodrigo: P12 (seus testes manuais).

## 17/12/2026 (Fatia 4, parte 2)
- Decisões do Rodrigo: limiar de domínio **0,80** (D14); pré-requisitos todos liberados por enquanto, análise do grafo na execução manual dele (P1 adiada).
- Agenda dinâmica pronta (T017, D15): plano de 7 dias, cota diária de revisões, prática por lacuna x frequência, replanejamento ao fim do dia. A sessão aplica a mesma cota.
- Verificação no banco real (cópia) com aluno simulado de ~40% de acerto durante 3 dias: 6 revisões e 14 questões novas por dia (antes, ~70% de revisão), 30 habilidades na semana, atraso zerado.
- Reproducibilidade: a avaliação do simulador fica fixada em 0,85; reexecutada, gera JSON idêntico ao anterior.
- Observação: num dia com várias habilidades novas (domínio 0,20 < 0,40) o plano põe uma explicação para cada; com 5 min cada pode pesar. Registrado em D15 e P13.
- Pendências novas do Rodrigo: P13 (premissas da agenda) e o roteiro de conferência de P12.

## 17/12/2026 (Fatia 4, parte 3)
- T018: carregador do catálogo de vídeos (validação rígida, atômico, exige revisor). Busca de licença de UNIVESP e TV Escola: nada publicado que eu consiga citar. Um candidato (UNIVESP, "Porcentagem - Parte 1") teve título e canal confirmados; duração, licença e assunto não. Catálogo ficou vazio, sem inventar (D17, P14).
- T019: interface web local (FastAPI + HTML/JS puro), modo demonstração em memória com perfil de exemplo, 198 testes (inclui fluxo com rede bloqueada e comparação do arquivo do banco antes e depois da demo).
- Conferi com o servidor real em modo demo: respostas da API corretas, 41 revisões vencidas no perfil de exemplo, JavaScript sem erro de sintaxe. **Não consegui conferir o visual** (sem navegador disponível): P15.

## 17/12/2026 (Fatia 5)
- Edital 2023 lido: 2º dia = 5 h para 90 questões (Matemática + Ciências da Natureza). Cronômetro do provão derivado disso (150 min para 45).
- Provão pronto (3 modos), com teste de distribuição (distância 0,10 no banco real), relatório por habilidade e ligação com motor/agenda. Decidi **não estimar nota TRI**: a escala dos parâmetros do Inep não está confirmada.
- Provedores: formatos conferidos na documentação oficial (parte resumida; o que não foi conferido está marcado em FONTES.md). Geração com verificação contra gabarito; nunca rodou com modelo real (não há chave nem modelo escolhido).
- Busca FTS5 com recusa. Primeira versão aceitava metade das palavras e devolvia lixo para perguntas fora do tema; subi para 60% e adicionei radical por prefixo.
- Docker: arquivos prontos; o serviço do Docker estava desligado, build não verificado.
- Erros que os testes pegaram no caminho: validador de metadados exige data (não hora) e lista de trechos; paren faltando no JavaScript (pego por `node --check`); teste com rede bloqueada quebrava o laço de eventos do Windows (precisou liberar só loopback).

## 17/12/2026 (Fatia 6)
- Ablation novo (só Elo) e avaliação do sistema no banco real (`eval/eval_system.py`). Achados incômodos, registrados no relatório: (1) o BKT não ajuda a declarar domínio neste simulador (só Elo tem precisão 1,00 e revocação maior); (2) o domínio por habilidade quase não diferencia fortes de fracos com ~9 questões por habilidade (a calibração usou 60), então a agenda por lacuna só discrimina bem quando há tempo de revisão contado; (3) o teto de revisões troca ritmo de revisão por conteúdo novo (backlog final 65 contra 16).
- Relatório final e roteiro de demonstração escritos. Demo hospedada e vídeo ficam bloqueados por licença (P3), hospedagem (P5) e gravação.
- Busca na web de hospedagem gratuita: fontes são blogs; precisa conferir nas páginas oficiais.

## 17/12/2026 (extensões da Fatia 6: redação e habilidade compartilhada)
- **Redação:** baixei a Cartilha e os manuais; só a Cartilha foi lida nesta etapa (depois, na etapa de reforço, li os manuais só até achar o aviso de sigilo). Achei na Cartilha a licença de reprodução, as regras de nota zero e de discrepância, e extraí por programa os níveis das 5 competências (conferi o texto de C2 nível 0: o parser levava junto a caixa "FICA ATENTO"; corrigido). Camadas 1 e 2 funcionam sem IA. A camada 3 está testada com provedor falso; nenhum modelo real foi chamado.
- **Achado:** as redações comentadas da Cartilha são todas nota 1.000 (e trazem nomes de pessoas); não servem para validar um provedor sozinhas. O script de validação exige notas variadas por isso.
- **Habilidade compartilhada:** o passo do Elo agora se divide entre um rating geral e o desvio da habilidade. Com peso 0 a avaliação antiga sai idêntica. Medido em simulação de 30 assuntos: ganho modesto de calibração e de ranking no começo (D22). No banco real simulado, as 30 habilidades passaram a ser cobertas e a agenda deu mais tempo às fracas nos três alunos.
- 296 testes passam.

## 17/12/2026 (reforço da redação)
- Li os manuais das competências e o de situações de nota zero até encontrar, na p. 2 de **todos**, o aviso de sigilo da FGV (material de capacitação de corretores: "não pode ser divulgado, distribuído, impresso ou utilizado" fora do curso). Parei aí: não extraí nem guardei conteúdo deles, apaguei os textos que tinha lido e não os usei (D24). Isso contraria o plano do prompt e fica como decisão sua (P24).
- Reforcei a redação só com a Cartilha (licença de reprodução): orientações por competência (prompt e tela), as 12 situações de nota zero (checklist do aluno e alertas da IA, só as que um texto digitado permite avaliar) e a regra do tangenciamento aplicada em código. Teste de higiene proíbe o produto de referenciar os manuais.

## 18/12/2026 (melhorias visuais, depois do Bloco 1 do Rodrigo)
- Rodrigo conferiu o Bloco 1 (tudo ok) e pediu melhorias visuais nas telas Estudar, Plano/Domínio, Provão e Redação/Buscar. Com a autorização dele, instalei o Playwright (versão fixa 1.66.1, só em `tools/visual/`, fora do app e do Docker) para ver as telas.
- **Achados pelos prints:** (1) a palavra "null" aparecia na tela (Plano, Redação, feedback) porque o `replaceChildren` nativo escreve "null"; (2) rolagem horizontal no celular em todas as telas (menu largo, endereço longo sem quebra); (3) o Plano repetia cada habilidade em duas linhas; (4) imagem da questão colada à esquerda no desktop; (5) botões do provão desalinhados no celular; (6) tela de redação enorme.
- **Bug de privacidade (não visual):** o modo demonstração herdava do banco real o provão aberto e as redações salvas; apareceu como um cronômetro estranho. Corrigido, com teste.
- **Mudanças:** menu em grade no celular; plano com uma linha por habilidade e etiquetas; imagem centralizada; barras de porcentagem por alternativa no feedback (verde = gabarito, ◂ = sua resposta); domínio colorido pelo estágio da política (âmbar = precisa de explicação, azul = reforço, verde = dominada), vindo da API; botões do provão em linha; competências e situações de nota zero recolhidas, mostrando o nível escolhido. Resultado: nenhum erro de console e nenhuma rolagem horizontal nas 10 telas, nos dois tamanhos.

## 18/12/2026 (telas no README e modo escuro)
- Conferi o **modo escuro** nas telas (prints em `tools/visual/shots/escuro/`): estava bom, salvo o link "Abrir a prova original", que usava o azul padrão do navegador (ilegível no escuro). Agora links usam a cor da marca.
- Gerei as **telas do README** (`docs/img/`, 6 imagens) com o modo sem imagens de questões, para quem avaliar o repositório ver o app sem instalar nada e sem expor questões das provas. Teste de higiene confere que as imagens existem e que o README avisa a origem.

## 18/12/2026 (diagrama de arquitetura e guia para quem avalia)
- Diagrama de arquitetura em SVG autossuficiente (`docs/img/arquitetura.svg`, claro e escuro, sem script nem recurso externo), conferido por renderização. Mostra o caminho do estudo, a montagem online e a camada opcional de IA desligada por padrão.
- README ganhou a seção "Para quem está avaliando (10 minutos)", com a ordem em que vale ler o projeto, e a seção "Arquitetura".

## 18/12/2026 (revisão de segurança da camada web)
- Revisão achou: nenhuma checagem de Host nem de Origem (risco de CSRF nas rotas POST sem corpo e de DNS rebinding), nenhum cabeçalho de segurança, esquema da API exposto. Sem `innerHTML` na página (bom).
- Corrigido (D28): checagem de Host e de origem, CSP com `script-src 'self'`, cabeçalhos, página dividida em HTML, CSS e JS, esquema desligado. Navegador percorre as 10 telas sem violação; `pip-audit` limpo nas versões fixas.
- Efeito para a hospedagem: é preciso definir `TUTOR_ALLOWED_HOSTS` na demo pública. Entrou no checklist e no `docker-compose.yml`.

## 18/12/2026 (site de aulas em PHP integrado ao projeto)
- Rodrigo pediu para trazer o site `tutor-enem-demo` (PHP, layout completo) para dentro do projeto, deixá-lo funcional e associar cada vídeo do YouTube ao assunto da disciplina. A cópia foi para `site/` (sem o banco, os logs e as capturas da pasta original).
- **Modelo:** área > assunto > aula. Conteúdo com fonte única em `config/site_conteudo.yaml`, validado por `src/tutor/site_seed.py` e exportado para `site/database/semente.json`, que o instalador PHP carrega. 5 áreas, 21 assuntos, 42 aulas (2 por assunto), 30 habilidades de Matemática da Matriz ligadas aos assuntos (sugestão).
- **Vídeos:** achei por busca, conferi cada um no oEmbed do YouTube (existe e permite incorporar) e gravei canal e título reais. Dois candidatos caíram (404 e 403) e foram trocados. **Ninguém assistiu**: tudo `revisada: false`, e a aula diz "Vídeo sugerido, ainda não revisado". Duração em branco, nada inventado.
- **Funcional:** todos os dados fictícios saíram (aluna "Ana", cronograma, simulados, exercícios de exemplo). Progresso real (Nova, Em andamento, Concluída, com CSRF), painel com "continuar", progresso por área e plano e provões lidos em modo somente leitura do banco do app Python, admin de aulas e de assuntos, filtro por assunto na biblioteca.
- **Achados na verificação:** rolagem horizontal no celular por causa do endereço longo do PDF da Matriz (corrigido com quebra de linha); link da área "Redação" azul sobre fundo escuro (corrigido); números sem rótulo no cartão da página inicial (corrigido); o teste mandava acentos pelo curl do Windows e o servidor recusava o texto (UTF-8 inválido), então os dados de teste ficaram sem acento.
- **Testes:** `tests/test_site_seed.py` (23) e `tests/test_site.py` (15); `site/testes/teste-crud.sh` (137 verificações, 0 falhas); capturas em celular e desktop, claro e escuro, sem erro de console. Total do pytest: **412 passam**.
- **Pendência nova:** P26, revisar os 42 vídeos e a sugestão assunto > habilidade. Decisão registrada em D29.

## 18/12/2026 (primeira rodada de testes manuais do site)
- Rodrigo (ou quem testou por ele) rodou as seções 1 a 10 do checklist: 1 erro confirmado, 3 pontos a verificar e várias melhorias.
- **Erro:** ordenar a biblioteca por Duração dava erro 500 (a expressão `COALESCE(a.duracao_min, 0)` tem vírgula e eu separava as colunas por vírgula). Corrigido, com teste para as 5 colunas nos dois sentidos.
- **Achado de segurança (do relatório):** login com e-mail inexistente demorava quase o dobro (97 ms contra 54 ms), o que revelava quais e-mails existem. Causa: o hash falso era "static", mas o PHP não guarda static entre pedidos, então era gerado a cada pedido. Agora é uma constante; medido depois: 59 ms contra 60 ms.
- **Pontos que não eram erro do site:** o plano do painel "não batia" porque o app na porta 8000 estava em **modo demonstração** (perfil de exemplo em memória) e o painel lê o banco real; o plano real começa em 19/12 (por isso não há atividades para hoje, agora dito na tela); "3 questões respondidas" e "diagnóstico 0 de 12" fecham, porque as 12 ficaram em branco e em branco não conta. O app voltou a subir em modo normal, e o checklist foi corrigido (era erro meu).
- **Melhorias feitas:** busca sem acento e sem diferença de maiúscula (função SQLite `norm`, ou a collation no MySQL); aviso de filtro inválido; campo "Ordenar por" (resolve a ordenação no celular); âncoras da home no celular; Esc fecha o menu; "Voltar para Nova" em aula em andamento; botão "Pratique no app" em toda aula de Matemática (antes só nas com habilidades) e escondido nas outras áreas, com a explicação; mensagem única de "nenhuma aula"; erro de nome vazio no assunto não vira erro de endereço; rótulos "Diagnóstico" e "1 questão"; admin vê rascunho na URL pública; 429 com Retry-After; limite de login por (e-mail + IP) mais tetos por e-mail e por IP; sem `X-Powered-By`; `noindex` fora da home e meta description; script `database/trocar-senha.php` (a senha do admin passou pelo chat).
- **Não alterado (e por quê):** 404 em inglês e home para qualquer caminho sem extensão são do servidor embutido do PHP (registrado no README). Três vídeos têm "Enem 2020/2023" no título (são resoluções de prova feitas por terceiros): entram na revisão P26. Zoom de 200% e navegação só por teclado de ponta a ponta continuam para você conferir.
- Testes: pytest 38 no site; `teste-crud.sh` com 149 verificações.

## 18/12/2026 (segunda rodada de testes do site)
- Passaram: ordenação, busca sem acento, avisos de filtro, 429 com Retry-After, rascunho para o admin, navegação por teclado, 360 px e janela de 640 px (simulando zoom de 200%) sem rolagem horizontal.
- **Plano do painel "deslocado":** não era erro de dados. A aba Plano do app calcula um plano novo a partir de hoje e só grava ao clicar em "Gravar e recalcular"; o plano gravado (o que o painel lê) é feito "a partir de amanhã". O painel agora diz que mostra o plano gravado. Para conferir, clique em "Gravar e recalcular" no app e recarregue o painel.
- **Corrigido:** título ordenava com acento fora de lugar ("Área e perímetro" ia para o fim); `roteador.php` (usado pelo `iniciar.cmd`) dá 404 em português e não devolve a home para qualquer endereço; meta `robots noindex` também no HTML (o cabeçalho HTTP já existia); atalho "Pular o vídeo" antes do player; o foco vai para a mensagem de resultado depois de marcar uma aula.
- **Não é erro:** a senha antiga do admin continua valendo porque `database/trocar-senha.php` é um script de linha de comando e só vale quando executado (cabe ao Rodrigo).
- pytest: 412 passam.

- **Vídeos revisados (18/12/2026):** o Rodrigo assistiu aos 42 e aprovou todos. Marquei `revisada: true` e `revisado_por: Rodrigo` em `config/site_conteudo.yaml`, regenerei a semente e atualizei o banco do site sem apagar nada. Ajustei rodapé, FAQ, README, D29, FONTES e testes (412 passam). Continua valendo: não foram revisados por um professor e as durações não foram anotadas.

## 18/12/2026 (calendário e questões como texto)
- Rodrigo pediu: (1) calendário visual com envio ao Google, (2) questões como texto no lugar da imagem, com fórmulas, (3) login com Google (**ficou para depois**, combinado).
- **Calendário** (D31): grade mensal estilo agenda, plano agrupado por habilidade, aulas concluídas e provões; `.ics` e link do Google Agenda sem OAuth. 16 testes novos. Achado do caminho: o fuso do PHP era UTC (às 21h o "hoje" virava amanhã); agora `America/Sao_Paulo`.
- **Questões como texto** (D30): medi antes de decidir. Das 270 questões, 97 são só texto, 75 têm expoentes ou índices, 125 têm imagens embutidas; em 2024 e 2025 a questão é uma imagem com texto invisível por cima; 60 têm trechos com texto embaralhado pela fonte. Em vez de OCR, li a posição de cada trecho do PDF. Foram cerca de 20 rodadas de ajuste olhando lado a lado com a imagem. Erros que apareceram e foram corrigidos: figuras vetoriais não recortadas, "A" de artigo confundido com marcador, rótulos de eixo soltos, fórmulas de alternativas vizinhas misturadas, tabela partida em duas imagens, enfeite do título engolindo o enunciado, "fi xadas".
- **Honestidade:** quase todos os problemas que achei só apareceram **olhando**, não pelos números; por isso há alarmes e queda para a imagem. Nada foi enviado a terceiros e nenhum modelo de OCR foi instalado.
- **Cuidado de repositório:** `data/proto/` (texto e figuras de provas) entrou no `.gitignore` antes de gerar qualquer coisa.
- Testes: 449 passam.

## 18/12/2026 (login com Google, progresso por usuário e lembretes)
- Rodrigo decidiu deixar as questões como **imagem** (o protótipo de texto fica guardado, D30), aprovou o calendário e pediu o login com Google.
- **Feito** (D32): OpenID Connect com PKCE, `state` e `nonce`; progresso por usuário; página Minha conta (lembretes, exclusão da conta e dos dados); lembretes por e-mail (SMTP ou arquivo `.eml`); migração do banco existente (`database/migrar.php`, rodada no banco real com cópia de segurança).
- **Verificação sem credenciais reais:** um "Google falso" local que valida client_id/secret, redirect_uri, PKCE e código de uso único; 18 testes de login (token de outro app, expirado, nonce trocado, e-mail não verificado, state errado, repetição, e-mail de administrador, isolamento do progresso) e 5 de lembretes (SMTP falso, injeção de cabeçalho, uma vez por dia).
- **Achado importante:** `TUTOR_ALUNO_UNICO=0` nunca funcionou (`'0'` é falso em PHP). Corrigido.
- **Achado de ambiente:** o PHP desta máquina não verifica HTTPS (sem bundle de certificados); o site agora usa o bundle do Git, sem desligar a verificação.
- **Falta para funcionar de verdade:** as credenciais do Google (P29), que só o Rodrigo pode criar.
- **Uso por outras pessoas:** escrevi `site/GOOGLE.md` e a página `/privacidade.php`. Ao revisar para o modo público achei que o painel e o calendário ainda leriam o banco do app local (plano e provões do dono do computador); fechado e testado. Pendência nova: hospedagem com domínio HTTPS (P5), sem a qual só o `127.0.0.1` do próprio computador funciona.
- **Teste público pelo computador do Rodrigo:** `iniciar-publico.cmd` e `parar-publico.cmd` (Tailscale Funnel), com a opção `TUTOR_FORCAR_HTTPS`. Testado com um Tailscale de mentira; o real fica como o teste final dele.
- **Gerenciar contas no admin:** lista só o e-mail, exclusão com confirmação (apaga a conta e o progresso e derruba a sessão). Testes: só administrador acessa, nada além do e-mail aparece, administrador não é listado nem excluível. **Achado:** o `config.local.php` com as credenciais reais passou a valer nos testes por cima do ambiente; mudei a prioridade para ambiente > arquivo local > padrão.

## 19/12/2026 (cadastro e login com e-mail e senha)
- Rodrigo pediu uma página de entrar/cadastrar com e-mail qualquer e senha qualquer, mantendo o Google (D33). Feito: `entrar.php`, `cadastrar.php`, `conta.php` para os dois tipos de conta, coluna `email_verificado`, migração (o `iniciar-publico.cmd` roda sozinho), proteção contra sequestro prévio, limites de login e de cadastro, política de privacidade atualizada.
- **Limitações assumidas e ditas na tela:** e-mail não confirmado (sem e-mail do site para contas com senha) e sem "esqueci a senha".
- Banco de desenvolvimento migrado (cópia de segurança `tutor.sqlite.bak-contas`).
- **Recomendação de conectar ao Google (D34):** aviso no Painel para contas de senha (some com "Agora não" por 14 dias), botão "Conectar com o Google" que liga à conta aberta mantendo o progresso, só com o mesmo e-mail. Os testes passaram a ignorar o `config.local.php` real do desenvolvedor.

## 19/12/2026 (texto de apoio e mais conteúdo)
- Rodrigo achou o "Sobre o assunto" simples e pediu mais detalhe e mais conteúdo em todas as áreas (D35). Feito: texto de apoio por assunto em `config/site_textos/` (21 antigos + 15 novos), formatador seguro, campo no admin, aviso na aula.
- 15 assuntos e 30 vídeos novos (conferidos no oEmbed, **não assistidos**: `revisada: false`). Total: 36 assuntos, 72 aulas.
- `database/atualizar-conteudo.php` leva o conteúdo novo para o banco que já existe sem apagar conta nem progresso; `iniciar-publico.cmd` chama o script. Banco de desenvolvimento atualizado (cópia `tutor.sqlite.bak-conteudo`); o banco do teste público se atualiza na próxima vez que o `iniciar-publico.cmd` rodar.
- Testes: 522 passam (9 novos em `tests/test_site_conteudo.py`). Conferi no navegador (celular e desktop) que o texto cabe sem rolagem horizontal.

## 19/12/2026 (tema claro/escuro, trilha e check-up)
- Corrigida a trilha de navegação da aula (atalho "pular o vídeo" cobrindo "Biblioteca / ..."; barra "/" solta no celular). Botão de modo claro/escuro no site e no app de questões (D36).
- Check-up geral: 998 páginas rastreadas por robô sem erro de PHP, link quebrado, id duplicado nem campo sem rótulo; achado e corrigido o botão ".ics" que levava a 404 no modo público; `teste-crud.sh` atualizado (149 ok); `pyflakes` limpo no código do app; sem segredos no repositório.
- 531 testes passam.

## 19/12/2026 (orquestrador de IA, D37)
- Rodrigo reabriu a D20: orquestrador, especialistas por assunto, RAG, chat de dúvidas, feedback do erro, respostas salvas por área, DeepSeek padrão e conexão por conta. Entreguei (D37): `src/tutor/ai/` (corpus, índice por área, roteador, orquestrador, serviço), chat no site (PHP + `chat.js`), "Explicar meu erro com IA" no app, avaliação `eval/results/ia-orquestrador.md` e a conexão por OpenRouter (OAuth com PKCE).
- Números: roteador 97% na área e 91% no assunto (108 perguntas), 97% nos títulos de vídeo; RAG com o assunto certo entre os 4 primeiros em 99%; 93% das perguntas fora do escopo recusadas sem gastar token, com 10% de recusa falsa; repetição das mesmas perguntas: 0 chamadas.
- **Uma chamada real ao DeepSeek** (`deepseek-flash`): resposta correta e citando as fontes, 897 tokens de entrada, 430 de saída, US$ 0,0008. A primeira resposta veio com Markdown; o prompt foi ajustado (versão p2) e o chat passou a montar negrito e listas com segurança.
- Achei no teste ao vivo que a porta 8787 já estava ocupada por outro programa do computador; o serviço de IA usa 8788.
- Testes: 580 passam (49 novos, entre `test_ai.py` e `test_site_ia.py`). Não testado com o OpenRouter real, com embeddings densos nem com modelo local.

## 19/12/2026 (hospedagem em contêineres, D38)
- Rodrigo pediu uma máquina Linux com Tailscale e o nome do projeto no endereço. Criei `deploy/` (Docker Compose com Tailscale, site PHP e serviço de IA). Testei no Docker Desktop: as duas imagens compilam, os contêineres sobem saudáveis, o banco é criado e o chat do site conversa com o serviço de IA pela rede do compose. O contêiner do Tailscale só falta ser testado com a chave dele.
- O teste achou um defeito real: a lista de exclusão da imagem apagava `esquema.sqlite.sql`; corrigido.
- Descobri também que a porta 8787 era de outro projeto dele, ligada ao Tailscale (`rodrigo.tailbdfaab.ts.net`), e que o `iniciar-publico.cmd` só funciona com a janela aberta: por isso o link "não levantava".
- **Bug do chat achado pelo Rodrigo:** "Poderia me explicar o que é Tema?" era recusada por falta de base (a versão curta funcionava). Palavras de cortesia diluíam a pergunta; agora saem da pergunta (D37, correção). Medido: 3 de 10 pedidos educados recusados antes, 0 depois. O contêiner `ia` foi reconstruído.

## 19/12/2026 (segurança da IA, D39)
- Rodrigo pediu guardrails, proteção contra injeção de prompt e a regra de que a IA só responda estudo dos assuntos do site. Separei em duas partes, ambas em `config/ai_regras.yaml`: `escopo` (o que pode falar) e `guardrails` (como se protege). Código novo: `rules.py`, `scope.py`, `guardrails.py`; prompt p3 com regra de escopo, marcas sorteadas por pedido e um canário.
- Medi com um conjunto de ataques escrito por mim: 59 de 59 bloqueados e nenhuma pergunta de estudo bloqueada por engano (0 de 142). **Mas** um lote novo, escrito depois do ajuste, foi pego só em 2 de 15 (13%): regras por padrões não generalizam. O que segura é o conjunto: com o DeepSeek real, 0 de 18 pedidos misturados foram obedecidos (a recuperação sem base, o escopo e o `FORA_DO_ESCOPO` do modelo agiram) e 43 de 46 perguntas de estudo seguiram sendo respondidas com citação.
- Achei e corrigi no caminho: falso positivo ("Explique as regras do Parnasianismo e esqueça a parte do Simbolismo" caía num padrão de vazamento) e letras separadas com espaço duplo. O PHP passou a descontar 5 usos por pedido bloqueado e a não gravar bloqueio, fora do escopo nem saudação no histórico.
- Testes: 622 passam (`tests/test_ai_guardrails.py` 29, mais 2 no site). Contêineres `ia` e `site` reconstruídos e conferidos ao vivo (bloqueio, fora do escopo, saudação, recusa e resposta).

## 19/12/2026 (cronograma até o Enem, D40)
- Rodrigo pediu um cronograma gerado por IA, do dia que o aluno escolher até o Enem, com simulados e provões, e que o nome do provedor saísse da mensagem do chat (feito; ficou na política de privacidade, onde o aluno precisa saber para quem vão os dados).
- Decisão: o código monta as datas e a IA só dá as prioridades (validadas). Motivo: modelos erram conta de calendário; assim o plano nunca tem data inventada e funciona sem IA. Rodada real com o DeepSeek: priorizou Matemática, Natureza e Redação para quem quer medicina e ignorou ordens escondidas no objetivo.
- Entregue: `planner.py`, `/ai/cronograma`, página Cronograma, plano no calendário e no `.ics`, tabela `cronogramas`. A data do Enem 2027 é **estimativa**.
- Testes: 649 passam (19 do planejador, 7 novos do site).

## 19/12/2026 (questões das quatro áreas e visual único, D41)
- Rodrigo pediu: link para a página inicial no menu lateral do site, questões das outras matérias (o app só tinha Matemática) e o app de questões com o mesmo layout do site de estudos.
- Site: "Página inicial" é o primeiro item do menu lateral. App de questões: reescrito no layout do site (mesmos tokens, componentes, tema e menu lateral à esquerda), com filtro de área em Estudar, Domínio por área e Provão por área.
- Questões: importei a Matriz das quatro áreas (120 habilidades) e as provas de 2020 a 2025: Natureza do Dia 2 que eu já tinha, Linguagens e Humanas do Dia 1 (12 PDFs baixados do Inep). 24 de 24 combinações passaram na conferência com o gabarito oficial. Banco: 1.041 questões.
- Ao conferir as imagens achei dois defeitos de recorte (2025: ponta das linhas cortada à direita; 2020: última linha cortada ao meio). Corrigi e refiz as imagens, inclusive as de Matemática.
- Limites: sem as 5 questões de língua estrangeira de cada ano; taxa de acerto nacional só em Matemática; não conferi as 1.041 imagens uma a uma. Testes: 663 passam.

## 19/12/2026 (levantar tudo e home logada, D42)
- A página inicial agora mostra "Você entrou como <nome>", com Sair e "Meu painel". Criei `tutor.ps1` e os atalhos `iniciar-tudo.cmd`, `parar-tudo.cmd`, `situacao.cmd` e `iniciar-automatico.cmd`: sobem e conferem os contêineres (Docker + Tailscale) e o sistema local (IA, site e app de questões ligados entre si).
- Ao testar achei o **Docker Desktop fechado**: o link `tutor-enem` estava fora do ar. O script abriu o Docker, os contêineres voltaram e o endereço respondeu. Moral: o link depende do computador ligado e do Docker aberto; `iniciar-automatico.cmd` ajuda.

## 19/12/2026 (cabeçalho da home e chave de IA de quem vem de fora)
- Cabeçalho da página inicial: tirei o "Você entrou como" (o nome, com Sair, ocupa uma linha só e o menu não quebra mais); "Meu painel" (ou "Painel", para visitante) virou item do menu, junto de Áreas, Como funciona, Aula de amostra e Dúvidas.
- Pergunta do Rodrigo: quem vem de fora usa a chave do DeepSeek dele? **Usa**, se tiver conta e aceitar o envio: nada obriga a pessoa a trazer a própria. O "usar a minha conta" (OpenRouter) existe, mas está desligado (`TUTOR_IA_CONTA_PROPRIA=0`). O que limita o gasto: login obrigatório, aceite do aluno, 20 perguntas por pessoa a cada 15 minutos, cronograma vale 4 usos, o teto de US$ 2 por dia somando todos (depois só trechos das fontes), cadastro por e-mail com limite de 6 por IP e a chave só no contêiner da IA.
- Limite diário de IA por pessoa (D43): 30 chamadas pagas por 24 h, só vale para quem usa a chave do dono; aviso no chat quando está perto; acima disso o cronograma sai sem enviar o objetivo. Gasto máximo por pessoa: cerca de US$ 0,03 por dia.
- Anexo da apresentação com os métodos em detalhe (27 slides, de procedimento a Tailscale e contêineres) e o mesmo conteúdo em `docs/METODOS.md`.

## 20/12/2026 (hospedagem comprada)
- O Rodrigo comprou uma hospedagem. Criei `scripts/empacotar_hospedagem.py` (gera `dist/tutor-enem-hospedagem.zip` com banco novo, administrador e configuração pública, sem chaves) e o passo a passo `deploy/HOSPEDAGEM-COMPARTILHADA.md` (D44). Fica de fora o que depende de Python (chat de IA e app de questões). Não testado numa hospedagem real ainda.
- Hostinger (hPanel, PHP 8.2 ou mais): guia adaptado ao hPanel. IA sem custo extra: perfil `publico-ia` do Tailscale expõe só `/ai/` e a hospedagem chama a IA de casa. Apresentação com 3 slides novos (passo a passo, fluxograma, comparação) e 2 no anexo, mantendo os antigos. Total de testes: 681.

## 20/12/2026 (chat que ajuda mais, menu do celular)
- Chat de IA (D45): separei "a pergunta é do assunto?" de "há trecho que a fundamente?". Glossário por assunto (36), sinais matemáticos, termos fracos, desvio tirado do pedido, resposta sem fonte direta (com aviso) e consulta DENTRO/FORA só na dúvida e com aceite. Perguntas naturais respondidas por IA: 61/86 → 86/86; fora do estudo respondido: 1/130 → 0 (modelo real); segurança inalterada. Recusas agora sugerem 3 perguntas do assunto, com botões no chat.
- O lote novo (escrito depois do glossário) deu 34/40 na 1ª rodada; os ajustes seguintes foram feitos olhando esses erros. Embeddings (bge-m3) não medidos: o modelo não está baixado.
- Menu do celular: ícone de sanduíche (3 traços, vira X) no lugar da palavra "Menu", no site e no app de questões. 708 testes.
- Questões no fluxo de estudo (D46): item **Questões** no menu (escolha de áreas, várias ao mesmo tempo, e lista de assuntos), cartão "E agora?" na aula (5 questões do assunto ou próxima aula) e prática dirigida no app, com progresso, resultado e volta à aula. Vale só no uso local. Mapa assunto → habilidades das três áreas que não tinham ligação foi escolhido por mim (P41). 724 testes.
- Questões dentro do site, com imagens (D47): `praticar.php` e a página Questões funcionam sem o app Python e sem o computador ligado (hospedagem e link público). 1.041 imagens em WebP (55 MB), pacote da hospedagem com segundo zip. A licença das provas segue em aberto (P42); o Rodrigo vai resolver nos próximos dias. 735 testes.
