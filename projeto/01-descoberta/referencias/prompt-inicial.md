# Prompt inicial: Tutor adaptativo para o Enem (MVP)

> Fonte original, guardada sem alterações em 17/12/2026. O prazo de 4 semanas citado na seção 16 foi substituído: o prazo real é 21/12/2026.

Você é meu parceiro de desenvolvimento neste repositório. Leia este documento inteiro antes de escrever código. Responda em português do Brasil. Escreva identificadores de código em inglês; documentação, interface e comentários em português.

## 1. Objetivo

Construir um MVP de tutor individual para o Enem. O sistema acompanha o desenvolvimento de um aluno, aumenta a dificuldade gradualmente, organiza o estudo numa agenda dinâmica, aplica um provão que simula um dia de Enem e dá feedback por questão. Só exibe conteúdo com fonte oficial citada e funciona offline por padrão, em qualquer PC. É um projeto de apresentação para uma proposta de emprego, então precisa ser demonstrável, medido com números e bem documentado.

## 2. Regras inegociáveis

1. Sem fonte, não entra. Toda questão, explicação e vídeo guarda: documento de origem, página ou URL, ano, licença, data de acesso, hash do arquivo e tags de habilidade. Texto gerado guarda também modelo, data, trechos usados e status de revisão. Um validador bloqueia a importação de qualquer registro sem esses campos.
2. Conteúdo gerado só com base, verificado e rotulado. Todo texto didático exibido é (a) trecho citado de fonte aberta, com link; (b) texto autoral escrito e revisado por mim; ou (c) texto gerado na montagem do projeto a partir do enunciado, do gabarito oficial, da habilidade da Matriz e de trechos recuperados das fontes, verificado contra o gabarito e com rótulo de origem visível ao aluno. Não gere explicação de conteúdo em tempo real fora disso. As exceções em tempo real são a correção de redação (seção 8) e resumos personalizados opcionais.
3. Offline e sem GPU. O produto completo funciona sem internet, sem GPU e sem IA generativa. Provedores de geração e internet só acrescentam recursos e ficam atrás de flags.
4. Determinístico antes de generativo. Dificuldade, próxima ação, agenda e provão são decididos pelo motor, nunca por LLM.
5. Progressão gradual. A dificuldade só sobe quando o domínio da habilidade passa do limiar e os pré-requisitos estão dominados.
6. Uso individual e local. Um aluno por vez, dados em SQLite no dispositivo, sem conta.
7. Provedor de geração intercambiável. Uma interface única aceita a API de DeepSeek, OpenAI (ChatGPT), Anthropic (Claude) ou outro provedor, ou um modelo local (Ollama ou llama.cpp). O usuário escolhe o provedor e informa a própria chave. Nomes e versões de modelos ficam em arquivo de configuração, nunca no código. A chave fica só no dispositivo (variável de ambiente ou arquivo local com permissão restrita), nunca no repositório nem no banco. Antes de enviar texto do aluno a uma API, peça consentimento explícito. Consulte a documentação oficial de cada API; não presuma compatibilidade entre elas.
8. Nunca invente URLs, textos didáticos, parâmetros, licenças ou resultados. Se algo faltar, registre um TODO em FONTES.md e siga em frente.

## 3. Arquitetura

Camada 0 (offline, sem GPU e sem IA generativa): motor adaptativo (Elo + BKT + revisão espaçada), agenda e provão, banco SQLite com questões, gabaritos, explicações rotuladas e trechos citados, e grafo de habilidades. Entrega o produto completo.
Camada 1 (IA leve embarcada, roda em CPU): classificador de tags, busca nas fontes com índice pré-calculado (ou busca por palavras com SQLite FTS5) e roteador de especialistas.
Camada 2 (opcional): provedor de geração (API ou modelo local), catálogo de vídeos do YouTube (só link e minutagem) e atualização do banco com provas novas do Inep.

Orquestrador, com dois papéis separados:
- Pedagógico (determinístico): lê o estado do aluno por habilidade e decide a próxima ação: explicar, praticar, mostrar vídeo ou revisar.
- Roteador de especialistas: escolhe o especialista (Linguagens, Ciências Humanas, Ciências da Natureza, Matemática, Redação) pela tag de habilidade ou, se faltar tag, pelo texto, usando a IA leve.

## 4. Motor adaptativo

Elo (por habilidade):
- P(acerto) = 1 / (1 + 10^((R_item - R_aluno) / 400)).
- Atualização: R_aluno += K * (acerto - P); R_item -= K_item * (acerto - P).
- Rating inicial do item a partir da taxa de acerto p dos microdados do Inep: R_item = 1500 + 400 * log10((1 - p) / p).
- Seleção: dentro da habilidade, escolher itens com P(acerto) entre 0,60 e 0,70.

BKT (por habilidade), valores iniciais a calibrar: p_init 0,20; p_learn 0,15; p_slip 0,10; p_guess 0,20 (5 alternativas).
- Acertou: p_post = p(1 - slip) / (p(1 - slip) + (1 - p) guess).
- Errou: p_post = p slip / (p slip + (1 - p)(1 - guess)).
- Depois: p = p_post + (1 - p_post) * learn.

Política de decisão (limiares em config/limiares.yaml, nunca fixos no código):
- p < 0,40: explicação.
- 0,40 <= p < 0,85: atividades de reforço.
- p >= 0,85: sobe a dificuldade e libera habilidades dependentes.
- Habilidade só destrava quando seus pré-requisitos têm p acima de um limiar configurável (sugestão inicial 0,70).

Revisão espaçada: começar com SM-2 atrás de uma interface que permita trocar por FSRS. Todo erro entra no caderno de erros e volta em intervalos crescentes.

A dificuldade empírica vem da taxa de acerto dos microdados. TRI/CAT completo fica fora do MVP.

## 5. Agenda de estudo

A agenda é dinâmica e não tem número fixo de semanas. Planeja os próximos 7 dias e replaneja ao fim de cada dia.
- Entradas: horas por dia, dias disponíveis e data da prova (opcional). Sem data, modo contínuo; com data, ajusta a intensidade ao tempo restante.
- Composição do dia: revisões vencidas primeiro; depois a habilidade a reforçar, escolhida pelo grafo (tamanho da lacuna vezes o peso da habilidade, calculado pelo número de itens de cada habilidade nas provas importadas); por fim prática misturando áreas.
- As quatro áreas se alternam ao longo da semana; a Redação entra na frequência que o aluno definir.
- Se faltar um dia, o plano se refaz a partir do estado atual, sem acumular atraso.

## 6. Provão e feedback

O provão simula um dia de Enem e é disparado por prontidão, não por calendário.
- Quando: sugerir quando todas as áreas têm cobertura mínima de habilidades e o domínio estimado se estabiliza (limiares em config). O aluno também pode pedir a qualquer momento. Existe um mini-diagnóstico desde o primeiro dia.
- Modo oficial: prova inteira de um ano do Inep, sem alterações. Modo montado: 45 questões por área, inéditas para o aluno, com distribuição de habilidades próxima à das provas e dificuldades misturadas.
- Formato: dia 1 e dia 2, com cronômetro. Confira durações e regras no edital do ano e registre em FONTES.md.
- Nota: acertos por área, comparados com a taxa de acerto nacional dos microdados. A nota de TRI do Inep não é reproduzível; mostre uma estimativa só onde houver parâmetros (edição 2020), marcada como estimativa.
- As respostas do provão atualizam Elo e BKT, e a agenda é replanejada.

Feedback por questão, em quatro níveis:
1. Sem gerar nada: gabarito, alternativa marcada, habilidade avaliada (texto da Matriz) e porcentagem de participantes que marcou cada alternativa (dado dos microdados; confirme no Leia-me).
2. Com fonte: trecho ou link da explicação da habilidade e vídeo com minutagem.
3. Comentário autoral: escrito e revisado por mim, para as questões mais erradas.
4. Explicação gerada na montagem: por que a alternativa certa está certa e por que cada errada está errada (seção 7). Na hora do estudo é só consulta.

Onde melhorar: relatório por área e habilidade (domínio antes e depois, habilidades mais fracas, erros mais comuns), que alimenta a agenda.

## 7. Geração na montagem

Script de build que, para cada questão importada, chama o provedor configurado (API ou local) enviando apenas: enunciado (e imagem, se houver), gabarito oficial, habilidade da Matriz e trechos recuperados das fontes.
- Pedir ao modelo a resposta que ele deduz e a explicação de cada alternativa. Se a resposta deduzida diferir do gabarito, descartar o texto: a questão fica nos níveis 1 a 3.
- Gravar origem 'gerada', modelo, data, trechos usados e revisada=falso em explanations e alt_explanations.
- Comando de revisão por amostragem para eu marcar revisada=verdadeiro; o app permite exibir só as revisadas.
- A verificação garante que a conclusão bate com o gabarito, não que o raciocínio esteja certo. Por isso o rótulo e a revisão.
- Registrar por provedor a taxa de aprovação na verificação, para comparar API e modelo local.
- Começar pela área do MVP e priorizar as questões mais erradas.

## 8. Redação

Três camadas:
- Sem IA: contagem de linhas e detecção de cópia dos textos motivadores (a cartilha do Inep diz que linhas copiadas são descontadas).
- Autoavaliação: o aluno atribui a própria nota por competência com o checklist dos critérios oficiais.
- IA opcional (provedor de geração): duas leituras independentes, cada uma com base recuperada dos manuais de correção das competências 1 a 5 e das situações de nota zero (página Outros documentos do Enem). A nota final é a média das duas, como na banca do Enem, por competência e total. A IA aponta, por competência, trechos com possíveis desvios, o que foi bem feito e dicas. Se as leituras divergirem muito, mostrar uma faixa e avisar que a confiança é baixa. Confira a escala de cada competência na cartilha.

Salvaguardas:
- Liberar a nota só para provedores testados com as redações comentadas da cartilha, medindo a diferença para as notas oficiais. Provedor sem validação mostra só o feedback, sem nota. Confira a licença de uso dessas redações.
- Aviso fixo na tela: 'nota estimada por IA, não é a nota do Inep; leve a redação a um professor'.
- Com API, o texto sai do dispositivo; exija consentimento explícito.

## 9. Fontes e importação

Fontes oficiais já conferidas (todas do Inep):
- Provas e gabaritos: https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos
- Matriz de Referência: https://download.inep.gov.br/enem/outros_documentos/enem_matriz_de_referencia_v1.pdf
- Outros documentos (cartilhas de redação 2018 a 2026, manuais de correção das competências 1 a 5, situações de nota zero, parâmetros dos itens de 2020): https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/outros-documentos
- Microdados (1998 a 2025, arquivos .zip): https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem

Licença: as páginas do Inep não informam licença específica, só o Termo de Uso geral do gov.br. Antes de empacotar questões no repositório, registre em FONTES.md o que o Termo de Uso e o Leia-me dos microdados permitem. Se houver restrição, guarde apenas metadados e link, e baixe o PDF para uso local.

Candidatas para conteúdo didático, ainda NÃO verificadas: MEC RED (recursos educacionais abertos), livros do PNLD, vídeos de canais públicos como TV Escola e Univesp. Verifique link e licença de cada uma e registre em FONTES.md antes de usar qualquer item delas.

Pipeline de importação: PDF oficial, extração de questões e gabaritos (PyMuPDF ou pdfplumber), guardar também a imagem de cada questão, revisão manual de uma amostra, mapeamento para habilidade, importação com o validador. Inspecione o Leia-me e o arquivo de itens dos microdados: ele pode trazer a habilidade de cada item e, em algumas edições, parâmetros. Os arquivos de respostas podem trazer a distribuição das alternativas marcadas. Confirme antes de depender disso e processe os arquivos grandes em lotes.

## 10. Tags e grafo de habilidades

As tags vêm da Matriz de Referência: área, competência e habilidade. Cada habilidade tem lista de pré-requisitos, definida por mim e revisada à mão, nunca gerada por modelo. Todo item (questão, explicação, vídeo) recebe tags. Para o MVP, comece por uma área só e amplie depois (pergunte-me qual).

## 11. Fluxo pedagógico por habilidade

1. Explicação com fonte, link e rótulo de origem.
2. Atividades de reforço com questões reais de provas anteriores.
3. Vídeo de fixação: catálogo curado (link, minuto inicial e final, tags). Nunca baixar vídeos; guardar só link e minutagem.
4. Revisão espaçada dos erros.

Sem internet, o vídeo é pulado e o sistema usa a explicação e as questões locais.

## 12. IA leve e hardware

Tudo da camada 1 roda em CPU, é treinado na minha máquina e empacotado como arquivos no projeto: classificador de tags (scikit-learn ou similar), índice de busca pré-calculado e parâmetros de dificuldade inicial dos itens. Fine-tuning de LLM (LoRA) fica fora do MVP. O modelo local de geração é opcional: o app detecta memória e GPU e só o oferece se couber. Máquina de desenvolvimento: RTX 3050 (confirmar se são 6 ou 8 GB de VRAM), Ryzen 5 8600G, 32 GB de RAM. Não assuma essa máquina para os usuários.

## 13. Escopo do MVP

Dentro: simulado diagnóstico inicial; trilha por área; sessão diária adaptativa; agenda dinâmica; explicação com fonte; reforço; vídeo de fixação; caderno de erros com revisão espaçada; provão (oficial e montado) com relatório por habilidade; feedback por questão em quatro níveis; redação com autoavaliação e correção por IA opcional; painel de evolução; modo offline completo; pipeline de importação com validador; interface de provedores de geração; modo demonstração.
Fora: TRI/CAT completo, DKT, fine-tuning de LLM, vários alunos e contas.

## 14. Stack e estrutura (sugestão; me avise se discordar)

Python, FastAPI, SQLite, pytest, interface web local (HTML com HTMX ou React). Estrutura:
- config/limiares.yaml e config/providers.yaml (sem chaves)
- data/raw, data/db
- src/tutor/engine (elo, bkt, spaced, policy)
- src/tutor/planner (agenda)
- src/tutor/exam (provão, relatório)
- src/tutor/orchestrator (pedagogical, router)
- src/tutor/ingest (pdf_inep, validator)
- src/tutor/knowledge (skills, graph)
- src/tutor/light_ai (classifier, search)
- src/tutor/providers (base, deepseek, openai, anthropic, ollama; cada um conforme a documentação oficial)
- src/tutor/feedback (níveis 1 a 4), src/tutor/essay
- scripts/build_explanations.py
- src/tutor/api, src/tutor/ui
- tests, eval (simulator, run_ablation)
- README.md, DECISOES.md, FONTES.md

Tabelas: sources, skills, skill_prereqs, items, explanations, alt_explanations, videos, student_skill, attempts, review_queue, study_plan, mock_exams, mock_exam_items, essays, providers (configuração, sem chave). Campos principais: items (enunciado, alternativas, gabarito, skill_id, source_id, elo_dificuldade, taxa_acerto_inep); explanations e alt_explanations (texto, origem, modelo, trechos_usados, revisada, source_id); student_skill (p_domina, elo_aluno, ultima_pratica); review_queue (proxima_revisao, intervalo, facilidade); study_plan (data, skill_id, tipo, duracao_min, feito); mock_exams (modo, data, nota_por_area, estimativa_tri); essays (texto, linhas, copia_detectada, autoavaliacao, nota_ia, faixa, provedor, leituras).

## 15. Avaliação

- Itens com fonte: 100%, medido pelo validador.
- Respostas da busca com trecho e link: 100%.
- Recusa correta em perguntas sem base (conjunto de teste fora das fontes).
- Alunos simulados: comparar Elo+BKT contra regras por nível (questões até atingir o domínio verdadeiro; erro de estimativa; AUC e log-loss na previsão da próxima resposta).
- Explicações geradas: taxa de aprovação na verificação contra o gabarito, por provedor (API contra local), e percentual sem erro conceitual na amostra que eu revisar.
- Redação: diferença média por competência entre a nota da IA e as notas oficiais das redações da cartilha, e diferença entre as duas leituras.
- Agenda: no aluno simulado, nenhuma revisão vencida fica sem entrada no plano e as habilidades fracas recebem mais tempo.
- Provão montado: distribuição de habilidades próxima à das provas, conferida contra a Matriz.
- Ablation: retirar um componente por vez (BKT, revisão espaçada, pré-requisitos, busca, explicações geradas) e registrar o efeito.
- Teste automatizado com a rede desligada: sessão completa sem erro.
- Acurácia do classificador de tags contra rótulos humanos em uma amostra.

## 16. Fases (o prompt assumia 4 semanas; o prazo real é 21/12/2026)

- Fase 0: repositório, esquema do banco, validador de fonte, importar a Matriz como habilidades e um ano de prova. Aceite: validador em 100% e FONTES.md preenchido.
- Fase 1: motor (Elo, BKT, revisão espaçada, política) com testes primeiro, mais o simulador. Aceite: testes passando e primeira comparação com a regra por nível.
- Fase 2: explicações com fonte, catálogo de vídeos, sessão de estudo, agenda dinâmica, offline. Aceite: sessão completa sem internet.
- Fase 3: interface de provedores, geração na montagem com verificação e rótulos, IA leve embarcada, tudo atrás de flag. Aceite: testes passam com e sem provedor.
- Fase 4: provão com relatório, redação com IA, ablation, relatório com números, README, Dockerfile, modo demonstração, demo hospedada e roteiro de demonstração com corte de internet no meio da sessão.

## 17. Distribuição e demonstração

Quem vai me avaliar não deve precisar instalar nada para ver o projeto, e quem instalar não pode ter receio. Entregue quatro coisas:
- Demo hospedada: versão web publicada em um serviço de hospedagem (confira os planos gratuitos atuais e me pergunte qual usar).
- Modo demonstração (flag DEMO_MODE) na demo: perfil de aluno de exemplo que reinicia a cada sessão, nenhum dado pessoal gravado, nenhuma chave de API no servidor, redação com IA desligada ou com limite de uso e teto de gasto no provedor. As explicações pré-geradas funcionam sem provedor.
- Repositório público no GitHub: README com instalação em um comando, Dockerfile e docker-compose, dependências com versão fixa (lockfile), nenhum script executado na instalação, nenhuma telemetria, e um teste automatizado que comprova que o modo offline não faz chamadas de rede. O README avisa que o app é offline e não envia dados. Pergunte-me qual licença de código usar. Para as questões do Inep, siga a checagem de licença da seção 9: com restrição, guarde só metadados e um script que baixa os PDFs oficiais.
- Vídeo de demonstração de 3 a 5 minutos, seguindo o roteiro, com corte de internet no meio da sessão.
Não distribua executáveis nem arquivos compactados com binários.

## 18. Como trabalhar comigo

- Comece pela Fase 0. Mostre um plano curto antes de codar e só me pergunte o que depender de decisão minha.
- Testes primeiro para o motor; commits pequenos; README e DECISOES.md atualizados a cada fase.
- Ao fim de cada fase, resuma: o que foi feito, o que falta e o que eu preciso verificar.
- Perguntas em aberto para me fazer no início: prazo da vaga; web local ou app; qual área começar; VRAM da placa; resultado da checagem de licença do Inep; quais provedores de API quero suportar primeiro; onde hospedar a demo; licença do código.
