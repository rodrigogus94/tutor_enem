# Métodos do Tutor Enem, em detalhe

Documento de consulta que acompanha o anexo da apresentação. Cada seção resume um método usado na arquitetura, com os valores reais do código e as decisões em [DECISOES.md](../DECISOES.md). O que não foi verificado está dito em cada seção e em `DECISOES.md`.

## Como o projeto foi conduzido
*Procedimento*

### Método de trabalho

- Método projeto-mvp: iniciação, descoberta, escopo, requisitos, desenho, plano, execução, verificação e encerramento, com um documento e um critério de pronto por fase.
- Seis fatias entre 17 e 21/12/2026; cada dia terminava num ponto de verificação com evidência (testes, relatório).
- Prioridades P1 a P4: o núcleo primeiro, e os diferenciais só depois; o que não coube foi cortado de baixo para cima.
- Registro vivo: diário, pendências, mudanças, 44 decisões (D1 a D44) e riscos com mitigação.
- Commits sempre manuais: o assistente só escreve a mensagem.

### Regras que valem para tudo

- Sem fonte, não entra: cada dado mostrado cita documento, local, ano, licença e data de acesso.
- Determinístico antes de generativo: motor, agenda, provão e cronograma são código; a IA redige ou prioriza, nunca decide nota nem data.
- Honestidade: cada decisão separa "verificado" de "não verificado"; números só entram se foram medidos.
- Segredos só em arquivos fora do Git (.env, config local); nunca no chat, no código nem na imagem.
- Consentimento antes de qualquer texto do aluno sair para um provedor.

**Notas.** O projeto nasceu de uma ficha (objetivo em uma frase, partes interessadas, restrições, princípios) aprovada em 17/12/2026, com prazo final de segunda, 21/12/2026. O plano tem fatias 1 a 6 e riscos R1 a R6 com mitigações (por exemplo, R2: extração de PDF do Inep com erros, mitigada guardando a imagem de cada questão; R5: Python 3.14 sem pacotes, resolvido fixando o 3.12). As decisões maiores têm contexto, decisão e consequência em DECISOES.md. Depois da fatia 6, o autor reabriu escopos: orquestrador de IA (D37), hospedagem (D38), segurança da IA (D39), cronograma (D40), quatro áreas (D41), lançador (D42), limite diário (D43) e hospedagem compartilhada (D44).

## De onde vêm os dados e como entram
*Dados*

### Fontes oficiais

- Provas e gabaritos impressos do Inep (PDF), Dia 1 (Linguagens e Humanas) e Dia 2 (Natureza e Matemática), 2020 a 2025.
- Tabela ITENS_PROVA dos microdados: habilidade oficial, gabarito e parâmetros TRI de cada item; lida por leitura parcial do ZIP (HTTP Range), sem baixar 1,7 GB.
- Matriz de Referência: 120 habilidades (H1 a H30 por área). Edital do Enem 2023: tempos e formato.
- Taxa de acerto e distribuição das alternativas dos participantes, lidas em fluxo dos microdados (só Matemática).
- Cada arquivo baixado tem o hash sha256 registrado em FONTES.md.

### Importação com trava

- A habilidade de cada questão vem da tabela oficial; nunca de um modelo (D7).
- O layout do PDF é medido em cada documento (colunas, régua, rodapé); a prova certa é escolhida pelo gabarito e pela cor do caderno.
- Se o gabarito do PDF divergir do da tabela, a importação para: 24 de 24 combinações de ano e área passaram.
- Cada questão vira uma imagem recortada do PDF (fidelidade total); o texto serve à busca.
- Validador de fonte em duas camadas: na importação e no banco (NOT NULL, CHECK, chaves estrangeiras).
- Licença das provas "a confirmar": banco e imagens ficam fora do Git.

**Notas.** PyMuPDF faz a extração (dependência opcional do extra ingest). Questões anuladas ficam de fora. Em Linguagens, as 5 questões de língua estrangeira de cada ano (inglês ou espanhol) não entram, e por isso as habilidades H5 a H8 ficam sem questão. Duas correções de recorte foram feitas ao conferir imagens: texto da coluna esquerda cortado em 2025 e a última linha cortada ao meio em 2020. Foram 1.041 questões importadas: Linguagens 240, Humanas 270, Natureza 266, Matemática 265.

## Motor adaptativo: Elo, BKT e SM-2
*Motor adaptativo*

### Estimativa de domínio

- Elo por habilidade: P(acerto) = 1 / (1 + 10^((item − aluno) / 400)); rating inicial 1500; passo 32 para o aluno e 4 para o item (o Inep já calibrou a dificuldade).
- Dificuldade inicial do item vem do parâmetro b do Inep: 1500 + 173,7 × b.
- BKT por habilidade: p_init 0,20; aprende 0,15; escorrega 0,10; chuta 0,20 (5 alternativas).
- Domínio efetivo = o menor entre o BKT e o Elo no item típico da habilidade: sem isso o BKT declarava domínio com 0% de precisão.
- Habilidade compartilhada: rating = geral + desvio por habilidade; 25% do passo vai para o geral.

### Decisão e agenda

- Limiar de domínio 0,80 (precisão ≈ 0,90, revocação ≈ 0,62 no simulador); abaixo de 0,40, a habilidade pede explicação primeiro.
- Seleção: o item cuja chance de acerto cai na faixa de 60% a 70%; depois do domínio, 45% a 55%.
- Prioridade da prática = (1 − domínio) / (1 + questões novas já feitas na sessão).
- SM-2 nos erros: facilidade inicial 2,5, mínima 1,3; revisão vencida vem antes de tudo.
- Agenda de 7 dias: 20 questões por dia, revisões até 30% (teto duro 60%), no máximo 5 por habilidade ao dia.
- Provão de uma área por vez, com tempo de 3,33 min por questão (Edital) e nota em % de acertos.

**Notas.** Tudo isso está em config/limiares.yaml: nada fica fixo no código, e os valores marcados como premissa foram calibrados no simulador com uma semente e avaliados com outra. A nota TRI do Inep não é reproduzível e não é estimada. Pré-requisitos entre habilidades só existem em Matemática e são preenchidos à mão (nunca por IA); nas outras áreas todas as habilidades ficam liberadas. O rating geral do aluno mistura as quatro áreas, uma simplificação dita.

## Como cada parte foi medida
*Como medimos*

### Motor e conteúdo

- Simulador com 300 alunos por cenário e 60 questões; calibração numa semente e avaliação em outra (2026).
- Ablation: só BKT declara domínio em 3 a 4 questões com precisão 0,00; só Elo e a regra por nível servem de comparação (a regra por nível erra: precisão 0,26 a 0,29).
- Itens-sonda aleatórios medem a previsão sem o viés da seleção (AUC e log-loss).
- Habilidade compartilhada: correlação com o domínio verdadeiro de 0,59 para 0,64 (ganho modesto, simulado).
- Rastreador do site: 998 páginas como visitante, aluno e administrador, sem erro.

### IA e segurança

- Roteador: 97% na área e 91% no assunto em 108 perguntas (acaso: 20% e 3%); 97% no assunto em 72 títulos de vídeo fora do treino.
- Recusa: 93% das perguntas fora do escopo, com 10% de recusa falsa; pedidos educados: 3 de 10 recusados antes, 0 depois.
- Guardrails: 59 de 59 ataques conhecidos; lote novo: 2 de 15; modelo real: 0 de 18 pedidos misturados obedecidos.
- Perguntas de estudo com o modelo real: 43 de 46 com citação.
- 675 testes automáticos, sem rede nos testes de IA (provedor de mentira).
- Todos os conjuntos de teste foram escritos pelo autor: pisos otimistas.

**Notas.** Os relatórios ficam em eval/results (comparacao-motor, multi-habilidade, avaliacao-sistema, ia-orquestrador, ia-seguranca). Cada relatório é gerado por um comando (python -m eval.run_comparison, eval.eval_ai, eval.eval_ai_security) e pode ser regerado. A segurança também tem uma rodada com o modelo real (--real), de custo em torno de US$ 0,05. Limites ditos: nenhum aluno real usou, nenhum professor revisou as respostas e as perguntas de teste vieram de quem escreveu o conteúdo.

## Orquestrador de IA
*Orquestrador de ia*

### Papéis e ordem

- Quem decide é código; o modelo só redige a partir dos trechos recuperados e é obrigado a citá-los.
- 1) valida o tamanho (3 a 600 caracteres); 2) guardrails de entrada; 3) escopo; 4) roteador; 5) respostas salvas; 6) RAG; 7) consentimento, orçamento e provedor; 8) modelo; 9) conferência da saída; 10) salva.
- Roteador: TF-IDF com palavras e pares de palavras, comparado ao centroide e ao vizinho mais próximo de cada assunto; se a confiança for baixa (< 0,12 ou margem < 0,015), pergunta em vez de chutar.
- Especialista = assunto + base de trechos + prompt próprio + modelo compartilhado (não há 36 modelos treinados).
- No site o assunto da aula já vale; o roteador só age sem assunto.

### Saídas e degradações

- Sem consentimento, chave, rede ou orçamento: só trechos das fontes, com a fonte citada.
- Sem base nas fontes: recusa antes de chamar o modelo (cobertura < 40% das palavras ou cosseno < 0,08).
- Pergunta fora do estudo: recusa com o motivo; saudação: resposta pronta.
- Resposta salva: a mesma pergunta, ou uma com cosseno ≥ 0,90 e os mesmos números, volta do banco sem custo.
- Feedback de erro de questão: conferido contra o gabarito oficial; se contradiz ou não chega a ele, é descartado.
- Rótulo obrigatório: gerada por IA, não revisada por um professor; para dúvidas aprofundadas, procure um professor.

**Notas.** O código está em src/tutor/ai: orchestrator.py (fluxo), router.py, store.py (RAG e respostas salvas), specialist.py (prompts), guardrails.py, scope.py, rules.py, planner.py (cronograma), corpus.py e service.py (FastAPI com segredo X-AI-Token). O serviço escuta só no contêiner (sem porta publicada) e o PHP é o único cliente. Quando o assunto vem da aula, as buscas são restritas a ele; a recusa por escopo no nível do assunto usa a pontuação do roteador (< 0,06) quando nenhum assunto se parece com a pergunta. Eventos de segurança são contadores, sem o texto do aluno.

## RAG: como os trechos são achados
*Rag*

### Base e índices

- Corpus: o texto de apoio dos 36 assuntos (Markdown), a descrição e as habilidades, em janelas de até 900 caracteres por parágrafo, cada uma com título e fonte.
- Um SQLite por área (data/ai/<área>.db): tabela de trechos, índice FTS5 e a tabela das respostas salvas.
- O índice é refeito sozinho quando a versão do conteúdo (um hash) muda.
- Os títulos dos vídeos entram no índice, mas só aparecem se a pergunta fala de vídeo ou aula; ficam fora do treino do roteador.

### Recuperação híbrida

- Lista 1: FTS5 com BM25, até 30 trechos. Lista 2: TF-IDF com cosseno (radicais de 6 letras mais pares de radicais), até 30.
- As listas se fundem por Reciprocal Rank Fusion: soma de 1 / (60 + posição); ficam os 4 melhores.
- Palavras de cortesia ("poderia", "explicar"...) saem só da pergunta, nunca do conteúdo.
- Embeddings densos (BGE-M3 ou multilingual-e5 via Ollama) têm interface e teste, mas estão desligados e não foram medidos.
- A recusa vem da cobertura: fração das palavras da pergunta presentes nos trechos (mínimo 0,40) e cosseno mínimo 0,08.
- O prompt manda citar [1], [2]...; citações que não existem são removidas e resposta sem citação é descartada.

**Notas.** A escolha por TF-IDF, FTS5 e RRF em vez de um banco vetorial foi proposital: roda em CPU, sem dependências pesadas e sem internet, e é explicável. A grade dos limiares de recusa está no relatório ia-orquestrador.md, com o custo de cada escolha (recusa falsa de 10% contra 93% das perguntas fora do escopo recusadas). O bug dos pedidos educados mostrou que o conjunto de teste precisava cobrir cortesia: 3 de 10 pedidos eram recusados e hoje nenhum.

## Prompt e guardrails
*Prompt e guardrails*

### Antes e dentro do modelo

- Regras em config/ai_regras.yaml, separadas em escopo (o que pode falar) e guardrails (como se protege).
- Entrada: o texto é normalizado (NFKC, sem invisíveis, letras de outros alfabetos, leet, letras separadas, ROT13, texto invertido, base64) e cada padrão tem peso; bloqueia com soma ≥ 1,0 de padrões distintos.
- Escopo: saudação tem resposta pronta; "escreva um poema", "traduza" e "faça minha redação" são recusados.
- Prompt p3: regra de escopo (responde só FORA_DO_ESCOPO), pergunta, histórico e trechos tratados como dado, pergunta entre marcas sorteadas a cada pedido e um canário.
- O modelo não tem ferramentas, banco nem segredos: o pior desvio é uma resposta fora do assunto.

### Depois do modelo e no site

- Saída barrada se contiver o canário ou 7 palavras seguidas do prompt do sistema, ou vier sem citação.
- Links, imagens e HTML removidos; citações inexistentes removidas; tamanho limitado a 4.000 caracteres.
- Histórico do chat tratado como não confiável: turnos com cara de injeção são descartados.
- Pedido bloqueado vale 5 usos, não entra no histórico e não vai para o log; contadores guardam só números.
- Limites por pessoa: 20 perguntas a cada 15 minutos e 30 respostas pagas por dia; teto de US$ 2 por dia no total.
- Resposta renderizada como texto (negrito e listas montados no DOM), nunca como HTML.

**Notas.** O limite mais honesto é este: regras por padrões acham o que foi previsto, e um lote novo de ataques passou 13 de 15 pela camada de entrada. O que segura é o conjunto de camadas. Os conjuntos de ataque estão em config/ai_ataques_teste.yaml (conhecidos, paráfrases da 2ª rodada, lote novo sem ajuste, misturados com estudo, legítimos parecidos com ataque). O limite diário por pessoa só conta chamadas que o serviço de fato cobrou e não vale para quem conectar a própria conta, para o administrador nem para o uso local.

## Provedores, cache e custo
*Provedores e custo*

### Provedores

- Interface única de provedores, tudo desligado por padrão; o padrão da IA é o DeepSeek (modelo flash), com o Claude Haiku 5.5 configurado como alternativa.
- A chave fica só no ambiente do contêiner da IA (DEEPSEEK_API_KEY); o navegador e o PHP nunca a veem.
- "Usar a minha conta": OAuth com PKCE do OpenRouter; a chave do aluno é cifrada com AES-256-GCM no banco e usada em uma chamada. Está desligado e nunca foi testado com o serviço real.
- Consentimento explícito antes de a pergunta sair; sem ele, só trechos das fontes.
- Nenhuma imagem de prova é enviada a terceiros.

### Cache e custo

- Resposta salva por área, com modelo, versão do prompt e versão do conteúdo: se qualquer um mudar, a antiga deixa de valer.
- Reprovada duas vezes pelos alunos, a resposta sai do ar; respostas da conta própria não entram no banco comum.
- Preço de estimativa (pico do DeepSeek): US$ 0,30 por milhão de tokens de entrada e US$ 1,20 de saída; uma pergunta custa cerca de US$ 0,001.
- Cada chamada registra tokens e custo; passou de US$ 2 no dia, só trechos.
- Um cronograma com IA custa menos de US$ 0,003; sem objetivo, a IA nem é chamada.

**Notas.** Esse desenho responde à pergunta sobre quem de fora usa a chave do dono: usa, se tiver conta e aceitar o envio, dentro dos limites por pessoa e por dia. O nome do provedor aparece na política de privacidade (consentimento informado), mas não nas mensagens do chat. O DeepSeek é uma empresa da China, o que está dito na política. Embeddings, modelo local (Ollama) e fine-tuning ficaram como extras não feitos.

## Cronograma: o algoritmo
*Cronograma*

### O que o código faz

- Entrada: início, primeiro dia do Enem, dias da semana, minutos por dia (20 a 300) e, opcionalmente, um objetivo de até 300 caracteres.
- Dias de estudo = os dias escolhidos entre as duas datas, menos a véspera (descanso); as duas últimas semanas têm 70% da carga.
- Conteúdo: cada assunto em ⌈80 min / tempo útil⌉ sessões, em rodízio ponderado entre as áreas (peso maior aparece mais cedo e mais vezes); assunto já concluído é pulado.
- Revisão rápida de 20 min aos 7 e aos 30 dias; depois do conteúdo, ciclos de revisão com assuntos prioritários em dobro.
- Simulado por área ou redação cronometrada a cada 14 dias (7 nas últimas 8 semanas); treino de redação semanal.
- Dois provões completos, com uma semana entre os dois dias, 330 e 300 minutos (Edital 2023).

### O que a IA faz, e a validação

- A IA recebe o objetivo e a lista de assuntos e devolve só um JSON: peso de 1 a 5 por área, até 8 assuntos a reforçar, resumo e dicas.
- A resposta é validada: pesos limitados, só códigos de assunto que existem, textos curtos, sem link nem HTML e sem o canário; se falhar, vale o padrão.
- O objetivo passa pelos guardrails e só vai à IA com o aceite e dentro do limite diário.
- Se não cabe tudo, o plano lista os assuntos que ficaram de fora; o mesmo pedido gera sempre o mesmo plano.
- No site: guardado por aluno, no calendário e no arquivo .ics; a data do Enem 2027 é estimativa.

**Notas.** A divisão é a decisão central: modelos de linguagem entendem bem um objetivo e erram conta de calendário; por isso a IA só prioriza e o código calcula cada data. As constantes (80 minutos por assunto, revisão aos 7 e 30 dias, simulados a cada 2 semanas) são escolhas do autor, sem estudo pedagógico por trás, e estão dadas como pendência de revisão. Em uma rodada real, para quem queria medicina e tinha dificuldade em Matemática e redação, o modelo subiu o peso dessas áreas; para objetivos com ordens escondidas devolveu pesos iguais.

## Site de aulas: contas e segurança web
*Site de aulas*

### Conteúdo e recursos

- PHP 8.2 com SQLite (e esquema MySQL pronto); conteúdo em YAML e textos de apoio em Markdown, validados em Python e levados por semente JSON ao instalador.
- O atualizador só acrescenta: contas, progresso e edições do painel não se perdem.
- Vídeos: só o código de 11 caracteres do YouTube é guardado, conferido no oEmbed; player em modo de privacidade (youtube-nocookie).
- Calendário com o plano, aulas concluídas, cronograma e provões; arquivo .ics e link do Google Agenda.
- Lembretes por e-mail (SMTP) só para conta com e-mail confirmado.
- Tema claro e escuro com os mesmos tokens do app de questões.

### Contas e proteção

- Login com Google por OpenID Connect com PKCE (S256), sem guardar token; quem entra pelo Google nunca vira administrador.
- E-mail e senha: hash do PHP (bcrypt), 8 a 72 caracteres, resposta genérica no erro, 5 tentativas por e-mail e por IP em 15 minutos.
- Sessão com cookie HttpOnly, SameSite Lax e Secure sob HTTPS, renovada ao entrar e encerrada após 2 horas parada.
- Token CSRF em todo formulário; cabeçalhos CSP (sem script em linha), nosniff e Referrer-Policy.
- Consultas preparadas; todo texto exibido é escapado; contas de senha sem e-mail confirmado não recebem mensagens.
- Modo público separado: o banco do app do dono nunca aparece.

**Notas.** A decisão sobre e-mail não confirmado (D33) impede usar o site para mandar e-mail a terceiros: contas de senha nascem com email_verificado igual a zero, e se o dono daquele e-mail entrar depois pelo Google, a conta passa a ser dele e a senha antiga é invalidada. A home mostra quem entrou (nome e Sair) e o painel é item do menu. A política de privacidade descreve cada dado guardado, o envio opcional de perguntas ao provedor de IA e como apagar o histórico e a conta.

## Tailscale: do link público ao site
*Tunelamento*

### Como funciona

- O contêiner ts (imagem tailscale/tailscale) entra na sua rede Tailscale com o nome tutor-enem: o endereço é https://tutor-enem.<rede>.ts.net, sem número de porta.
- Modo userspace (TS_USERSPACE): não exige /dev/net/tun nem privilégios.
- MagicDNS dá o nome; o certificado HTTPS é emitido pelo Tailscale para o domínio da rede (TS_CERT_DOMAIN).
- O Funnel publica esse nome na internet pela infraestrutura do Tailscale: não há porta aberta no roteador, nem IP público, nem domínio comprado.
- A configuração é um arquivo (serve-publico.json): TCP 443 com HTTPS, e a raiz "/" vira proxy para http://site:8080 dentro da rede do compose.

### Operação e cuidados

- TUTOR_ACESSO=publico liga o Funnel; privado desliga (AllowFunnel falso) e só a sua rede Tailscale acessa.
- A chave de autenticação (TS_AUTHKEY) só vale na primeira vez; depois o estado fica no volume ts-state. Sem chave, o script mostra o link de autorização.
- O site só publica 127.0.0.1:8081 no computador, para conferência; de fora, só pelo Tailscale. O serviço de IA não tem porta publicada.
- TUTOR_FORCAR_HTTPS=1 marca o cookie de sessão como Secure; o retorno do login do Google usa o endereço .ts.net.
- O link só existe com o computador ligado e o Docker aberto; para ficar no ar 24 h, o mesmo compose roda num servidor Linux.
- Funnel e certificados dependem de ligar MagicDNS e HTTPS no painel do Tailscale.

**Notas.** A escolha do Tailscale resolveu três problemas de uma vez: nome profissional fixo, HTTPS válido sem configurar certificado e acesso de fora sem abrir porta. O arquivo de configuração do serve usa a variável TS_CERT_DOMAIN, preenchida pelo próprio contêiner. A alternativa anterior (iniciar-publico.cmd com portas locais e janela aberta) dependia de uma janela e falhava com o Docker ocupando portas. Testado ponta a ponta no endereço real, com o login do Google funcionando.

## Docker e implantação
*Contêineres e implantação*

### Três contêineres

- ts (Tailscale), site (php:8.2-cli, servidor embutido com 4 processos) e ia (python:3.12-slim com lockfile próprio, FastAPI).
- Segredos só em deploy/.env (fora do Git); o compose recusa subir sem o segredo entre o site e a IA.
- Cada imagem tem um .dockerignore por lista de permissão: conferi dentro das imagens que não vão banco, credencial nem token.
- Usuários sem privilégio (www-data e uid 10001); a IA escuta em 0.0.0.0 só na rede do compose.
- Volumes: ts-state, site-data (banco) e ia-data (índices e respostas salvas); restart unless-stopped.
- Healthchecks: o site responde a /index.php; a IA aceita conexão na porta 8788.

### Subida e manutenção

- O entrypoint do site é idempotente: cria o banco e o administrador na primeira vez, migra e atualiza o conteúdo a cada início.
- tutor.ps1 e os atalhos (iniciar-tudo, parar-tudo, situacao, iniciar-automatico) abrem o Docker Desktop se preciso, sobem, esperam a saúde e conferem o Tailscale.
- O mesmo script sobe o sistema local: IA, site e app de questões em portas livres, ligados entre si.
- Só para os processos que ele mesmo iniciou (PIDs em data/run), nunca por nome; nunca imprime segredos.
- Atualizar o código = iniciar-tudo.cmd docker -Reconstruir.
- Limites: o PHP embutido serve dezenas de pessoas; para mais, Nginx com PHP-FPM.

**Notas.** Um erro real do primeiro teste de imagem: a regra *.sqlite* apagava esquema.sqlite.sql da imagem; corrigida e coberta por teste (tests/test_deploy_files.py). O primeiro teste do lançador também achou o Docker Desktop fechado e o link fora do ar. A tarefa agendada de início automático só é criada se a pessoa rodar iniciar-automatico.cmd e pode ser removida com -Remover.

## App de questões: quatro áreas, local e seguro
*App de questões*

### Funcionalidades

- FastAPI local com uma página de HTML e JavaScript puros (sem CDN, sem HTMX), no mesmo visual do site: tokens, componentes, menu lateral e tema.
- Estudar com filtro por área; Plano de 7 dias recalculado; Domínio agrupado por área; Buscar com fonte; Redação; Provão por área.
- Feedback com gabarito, habilidade, fonte, distribuição das alternativas dos participantes e domínio estimado (acerto nacional só em Matemática).
- Busca em SQLite FTS5 que recusa a resposta quando não há base.
- Redação em três camadas: contagem de linhas e alerta de cópia, autoavaliação pelos critérios da Cartilha e leitura por IA só com provedor validado contra redações com nota oficial.

### Segurança e modos

- Só aceita a própria máquina: confere o cabeçalho Host (contra DNS rebinding) e a origem de envios (contra CSRF).
- CSP sem script em linha, nosniff, Referrer-Policy e frame-ancestors none; a rota estática não sai da pasta.
- Offline por padrão e sem telemetria; testes rodam com a rede bloqueada.
- IA opcional (TUTOR_ENABLE_AI=1) e nunca na demonstração pública.
- Modo demonstração: banco copiado para a memória, perfil de exemplo, nada gravado; modo sem imagens de provas (licença em aberto).
- Explicação do erro por IA nas quatro áreas, escolhendo o assunto do site da área da questão.

**Notas.** O motor, a agenda e o provão são os mesmos para as quatro áreas; o provão guarda a área em cada prova (coluna area em mock_exams, com migração automática de bancos antigos). O lançador define TUTOR_SITE_URL para o menu levar de volta ao site, e o site define TUTOR_APP_URL para levar ao app. Limites ditos: pré-requisitos, vídeos curados e taxa de acerto nacional só existem para Matemática, e o plano e a prontidão do provão usam limiares calibrados só com Matemática.

## Tecnologias usadas
*Tecnologias*

### Python (app, motor e IA)

- Python 3.12 fixo (compatível com as imagens Docker e com pacotes prontos); SQLite da biblioteca padrão, sem ORM.
- FastAPI + Uvicorn + Pydantic para a API do app e o serviço de IA; PyYAML para configuração; pytest para os testes.
- PyMuPDF só na montagem do banco (extra opcional); NumPy no recorte das imagens.
- TF-IDF, FTS5, Elo, BKT, SM-2 e RRF escritos no projeto, sem biblioteca de aprendizado de máquina: roda em CPU e é explicável.
- Lockfiles próprios para a imagem mínima.

### PHP, contêineres e ferramentas

- PHP 8.2 (pdo_sqlite, sqlite3, mbstring, curl, openssl); SQLite, com esquema MySQL equivalente.
- HTML, CSS e JavaScript puros, sem CDN: tokens de design, tema claro e escuro, menu lateral, acessibilidade (foco, contraste conferido por teste).
- Docker Compose com Tailscale; PowerShell para o lançador; Playwright só como ferramenta de desenvolvimento para capturas de tela.
- Provedores de IA: DeepSeek (padrão), Claude Haiku 5.5 (alternativa), OpenRouter (conta própria, desligado), Ollama (vazio).
- Sem telemetria e sem recurso de terceiros na página, exceto o player do YouTube em modo de privacidade.

**Notas.** A regra de projeto foi manter poucas dependências e tudo explicável: os componentes de recuperação e de adaptação são pequenos, testados e medidos, em vez de caixas-pretas. Há testes que vigiam isso: nenhum recurso de terceiros nas páginas, nenhuma cor fixa no CSS fora dos tokens, nenhum innerHTML no JavaScript do app e a ausência de chave nos arquivos.

## Privacidade e dados pessoais
*Privacidade*

### O que o sistema guarda

- Conta: nome e e-mail do Google (e o identificador), ou e-mail e hash da senha; nunca token nem senha do Google.
- Progresso das aulas, histórico do chat por assunto, cronograma e o aceite da IA, todos por conta.
- Chave do OpenRouter, se a pessoa conectar: cifrada com AES-256-GCM.
- Respostas salvas guardam só pergunta e resposta, sem nome; o log guarda categorias e números, nunca o texto.
- Cookie de sessão técnico; a escolha do tema fica só no navegador.

### O que sai e como controlar

- A pergunta, o texto de apoio e as últimas trocas só vão ao provedor de IA depois do aceite; não escreva dados pessoais.
- O objetivo do cronograma (até 300 caracteres) só vai com o aceite e o limite diário.
- Terceiros: Google (login), YouTube (player em modo de privacidade), provedor de IA e o Tailscale (túnel do link).
- A pessoa apaga o histórico, retira o aceite e exclui a conta em Minha conta; a exclusão leva progresso, chat e cronograma.
- Imagens e texto das provas do Inep não vão ao repositório, à demonstração pública nem a provedores.
- A política de privacidade do site descreve tudo isso.

**Notas.** O princípio original era que nenhum dado sai do computador do aluno; o chat e o cronograma com IA contrariam isso de propósito e por isso são opcionais, dependem do aceite e estão declarados. Em hospedagem pública cada pessoa tem a sua conta, e o banco do app do dono nunca aparece.

## Hospedagem compartilhada: Hostinger e IA em casa
*Hospedagem compartilhada*

### O pacote e a Hostinger

- scripts/empacotar_hospedagem.py gera dist/tutor-enem-hospedagem.zip: só app/, public/ e os scripts do banco; sem testes, atalhos .cmd, backups nem o config.local.php desta máquina.
- Cria um banco SQLite novo (36 assuntos, 72 aulas) e um administrador de senha aleatória, mostrada uma única vez no terminal.
- Escreve o config.local.php em modo público: uma conta por pessoa, cookie só por HTTPS, retorno do Google já com o domínio e nenhuma chave.
- Arquivos .htaccess negam o acesso direto a app/ e database/; o domínio deve apontar para public/ (no hPanel, pasta personalizada do subdomínio).
- Página verificar-<código>.php, de nome aleatório, confere PHP 8.2 ou mais, extensões e permissões, e deve ser apagada depois.
- Passos no hPanel: PHP 8.2 ou 8.3, Gerenciador de arquivos, subdomínio, SSL, conferência, login do administrador.

### A IA continua em casa, sem custo extra

- Hospedagem compartilhada não roda Python: o serviço de IA segue no Docker do computador, e o site chama por HTTPS (ia_url e ia_token no config.local.php).
- O perfil TUTOR_ACESSO=publico-ia usa serve-publico-ia.json: a raiz vai para o site e só o caminho /ai/ vai para a IA (http://ia:8788/ai/).
- Proteção: token compartilhado (mínimo de 16 caracteres, comparado em tempo constante), 401 sem ele, documentação da API desligada e teto global de US$ 2 por dia.
- Os limites por pessoa (20 perguntas por 15 minutos, 30 respostas pagas por dia) são aplicados pelo site na hospedagem; a chave do DeepSeek fica só no deploy/.env do computador.
- Computador desligado: o site continua e o chat avisa que a IA está fora do ar; o app de questões continua só local.
- Não verificado: a subida em hospedagem real, o comportamento do prefixo /ai/ no Funnel e a chamada de saída da Hostinger até o Tailscale.

**Notas.** Esta é uma segunda forma de hospedar, que convive com a primeira (os três contêineres com Tailscale). O pacote é montado neste computador e enviado por Gerenciador de arquivos ou FTP; o guia passo a passo está em deploy/HOSPEDAGEM-COMPARTILHADA.md. O que o pacote fecha: nenhum segredo vai para a hospedagem além do token da IA e, se o autor quiser, as chaves do Google, escritas à mão no config.local.php. Quatro testes automáticos cobrem o pacote: conteúdo mínimo, configuração sem chave, nenhum valor secreto da máquina no zip e pastas protegidas. Ligar a IA expõe o serviço pela internet, protegido só pelo token; por isso o limite diário e o teto global continuam valendo. Decisão D44.

## Resumo: camada, método e onde está
*Resumo*

| Camada | Método | Onde |
|---|---|---|
| Dados | Provas, gabaritos, ITENS_PROVA e Matriz do Inep; importação com conferência de gabarito | src/tutor/ingest, D7, D12 |
| Motor | Elo + BKT + SM-2, domínio = mínimo, habilidade compartilhada, agenda de 7 dias | src/tutor/engine, D9 a D15, D22 |
| Roteador | TF-IDF com centroide e vizinho mais próximo; pergunta quando duvida | ai/router.py, D37 |
| RAG | FTS5 (BM25) + TF-IDF fundidos por RRF; recusa por cobertura; um SQLite por área | ai/store.py, D37 |
| Modelo | Prompt p3 com escopo, marcas sorteadas e canário; DeepSeek por padrão | ai/specialist.py, D37, D39 |
| Segurança da IA | Guardrails de entrada e saída, escopo, limites por pessoa e teto diário | ai/guardrails.py, D39, D43 |
| Cronograma | Datas pelo código; prioridades pela IA em JSON validado | ai/planner.py, D40 |
| Site | PHP + SQLite, contas (Google PKCE e senha), CSRF, CSP, calendário e .ics | site/, D29 a D36 |
| Túnel | Tailscale: nome tutor-enem, HTTPS e Funnel sem abrir porta | deploy/, D38 |
| Contêineres | Compose com ts, site e ia; lista de permissão, healthchecks e volumes | deploy/, D38 |
| Subida | tutor.ps1 e atalhos: Docker, sistema local e conferência | tutor.ps1, D42 |
| Hospedagem compartilhada | Pacote PHP + SQLite para o hPanel; a IA fica em casa, chamada pelo Funnel (/ai/) com token | scripts/empacotar_hospedagem.py, D44 |

Tabela de consulta rápida. Os detalhes de cada linha estão nos slides anteriores deste anexo e em DECISOES.md (D1 a D44).

