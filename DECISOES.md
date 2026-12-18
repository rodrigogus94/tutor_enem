# Decisões

Registro curto das decisões do projeto (contexto, decisão, consequência). Decisões maiores ganham um ADR em `projeto/04-desenho/decisoes/`.

## D1. Stack: Python, SQLite, FastAPI, pytest, interface web local
- **Contexto:** prazo de 4 dias; produto offline, individual e demonstrável sem instalação.
- **Decisão:** Python com SQLite da biblioteca padrão (sem ORM), pytest, FastAPI para a API e HTML com HTMX para a interface (a confirmar na Fatia 4).
- **Consequência:** poucas dependências, instalação simples, o mesmo código serve para o uso local e para a demo.

## D2. Python 3.12 fixo
- **Contexto:** o Python padrão da máquina de desenvolvimento é o 3.14. Há pacotes prontos para ele, mas o 3.12 é o mais compatível com imagens Docker e com o computador de quem for avaliar.
- **Decisão:** `requires-python >= 3.12`, ambiente virtual em `.venv` criado com o 3.12.9, Docker com `python:3.12-slim`.
- **Consequência:** nenhuma dependência depende de recursos do 3.13 ou 3.14.

## D3. A regra "sem fonte, não entra" vale em duas camadas
- **Decisão:** o validador (`tutor.ingest.validator`) rejeita o registro com mensagem clara; o banco repete a trava com NOT NULL, CHECK e chaves estrangeiras. Texto gerado exige modelo, data e trechos usados, e começa sempre com `revisada = 0`.
- **Consequência:** nem um script esquecido consegue gravar conteúdo sem origem. A tabela `providers` não tem coluna de chave de API (há teste para isso).

## D4. Repositório público guarda metadados, não o texto das questões (provisório)
- **Contexto:** as páginas do Inep citam a licença CC BY-ND 3.0 (sem derivações), mas a confirmação ainda não foi feita e o alcance sobre PDFs e microdados é desconhecido (ver FONTES.md, seção 2).
- **Decisão provisória:** `data/raw/` e `data/db/` ficam fora do Git. O repositório terá metadados, links e um script de download. Revisar quando a licença for confirmada.
- **Consequência:** quem clona o projeto precisa rodar o script de download para ter as questões. A demo hospedada precisa de uma decisão própria sobre o conjunto de questões.

## D5. Identificadores em inglês, documentação e interface em português
- **Decisão:** nomes de código em inglês; as colunas do banco seguem os nomes do prompt (em português), porque fazem parte do vocabulário do domínio.

## D6. PyMuPDF é dependência opcional (`ingest`)
- **Contexto:** o `pymupdf` 2.2 arrasta pacotes pesados (onnxruntime, numpy etc.), e só serve para importar PDFs.
- **Decisão:** fica no extra `ingest` do `pyproject.toml`. O app em execução depende só de PyYAML.
- **Consequência:** a instalação do produto continua leve; quem monta o banco usa `pip install -e ".[ingest,dev]"`.

## D7. A habilidade de cada questão vem da tabela oficial ITENS_PROVA
- **Contexto:** o PDF da prova não diz a habilidade avaliada, e a regra do projeto proíbe inventar dados.
- **Decisão:** o mapeamento questão → habilidade usa `CO_HABILIDADE` dos microdados do Inep. O caderno é identificado comparando o gabarito do PDF com o da tabela; a importação exige exatamente uma prova compatível e para se houver divergência fora das questões anuladas.
- **Consequência:** nenhum mapeamento é gerado por modelo. Questões anuladas ficam fora do banco.

## D8. Cada questão tem imagem; o texto serve para busca e alternativas
- **Contexto:** gráficos, tabelas e fórmulas saem embaralhados na extração de texto, e algumas alternativas são figuras.
- **Decisão:** a interface mostra o recorte do PDF original (duas colunas empilhadas quando a questão atravessa a página, com detecção de páginas de coluna única). O texto extraído é guardado para busca. Cinco questões têm alternativas só em figura (143, 153, 158, 167, 172).
- **Consequência:** fidelidade visual total à prova oficial. Textos de alternativas em figura ficam vazios no banco.

## D9. Domínio efetivo = mínimo entre o BKT e o Elo no item típico da habilidade
- **Contexto:** o seletor mantém o aluno em ~65% de acerto; o BKT ignora a dificuldade do item e lê isso como domínio. No simulador, só com BKT o domínio saía declarado após 3 a 4 questões com 0% de precisão (ver `projeto/07-qualidade/avaliacao-motor.md`).
- **Decisão:** `mastery = min(p_BKT, P_Elo(aluno, item de referência))`, com item de referência = mediana dos ratings iniciais da habilidade. Política, desbloqueio de dependentes e faixa-alvo usam esse valor.
- **Consequência:** precisão de 0,88 a 1,00 nas declarações, ao custo de declarar mais tarde. Sem limiar novo. A chave `elo_gate=False` mantém o comportamento antigo para o ablation.

## D10. Limiares calibrados no simulador; o do prompt (0,85) fica até decisão do Rodrigo
- **Decisão:** calibração com semente 1, avaliação com semente 2026. `k_aluno = 32` e os parâmetros do BKT dados no prompt permanecem (a grade não achou ganho relevante). O limiar 0,80 tem melhor F1 e fica **recomendado**, não aplicado.
- **Consequência:** `config/limiares.yaml` seguia com 0,85. **Substituída pela D14** (0,80 adotado em 17/12/2026).

## D11. Avaliação com itens-sonda
- **Contexto:** o seletor iguala a P(acerto) dos itens servidos, então AUC medido só neles não discrimina.
- **Decisão:** relatar as duas medidas: nos itens servidos (como pede o prompt) e em sondas aleatórias, que não alteram o aluno nem o sistema (há teste para isso).

## D12. Layout do PDF detectado em cada documento, e prova escolhida pela cor do caderno
- **Contexto:** de um ano para o outro mudam a posição do título, a régua do topo, o separador das colunas, o rodapé e o formato das alternativas; alguns títulos vêm fundidos em outro bloco de texto. Provas adaptadas (por exemplo, Laranja/Braille) têm o mesmo gabarito mas itens diferentes.
- **Decisão:** `detect_layout` mede a geometria no próprio PDF; os títulos são achados por linha; a prova da tabela do Inep é escolhida pelo gabarito **e** pela cor do caderno, lida do PDF do gabarito. Gabarito em branco vira "anulada". Se ainda houver ambiguidade entre provas com itens diferentes, a importação para.
- **Consequência:** 6 anos (2020 a 2025) importam sem ajuste manual: 265 questões, 5 a 12 por habilidade. O texto das alternativas é melhor esforço (2020 e 2021 vêm sem texto); a imagem da questão é a referência.

## D13. Sessão: revisão vencida primeiro; prática por prioridade = lacuna / (1 + já praticado)
- **Contexto:** rodando a sessão contra o banco real (265 questões), escolher sempre a habilidade de menor domínio prendia o aluno que erra: 150 respostas cobriram só 8 das 30 habilidades (uma delas 43 vezes).
- **Decisão:** a habilidade é escolhida por `(1 - domínio) / (1 + questões novas já feitas na sessão)`; empate pela ordem da habilidade. Determinístico. Revisões vencidas continuam vindo antes de tudo.
- **Consequência:** 25 de 30 habilidades cobertas, no máximo 16 questões por habilidade. Em contrapartida, com acerto baixo (~35%) as revisões vencidas dominam a sessão (106 de 150 passos); o limite de revisões por dia fica para a agenda (T017).
- **Explicação:** o primeiro contato com uma habilidade de domínio baixo mostra o texto da Matriz (citado, com fonte). Textos gerados ficam para a Fatia 5.

## D14. Limiar de domínio 0,80 adotado; pré-requisitos começam todos liberados
- **Decisão do Rodrigo (17/12/2026):** `limiar_dominio = 0,80` (o prompt dizia 0,85). Motivo: no simulador, a revocação sobe de ~0,33 para ~0,62 com precisão de ~0,90 (ver `projeto/07-qualidade/avaliacao-motor.md`).
- **Pré-requisitos:** por enquanto todas as habilidades ficam liberadas desde o início. O grafo continua sendo feito à mão pelo Rodrigo (nunca gerado por IA) e será analisado melhor na execução manual dele, depois que o MVP fechar (P1).
- **Consequência:** a avaliação do simulador continua com a referência de 0,85 fixada em `eval/simulator.py` (resultados reproduzíveis, conferido byte a byte), e o 0,80 entra como variante. Os testes leem o limiar da configuração em vez de repetir o número.

## D15. Agenda: cota diária de revisões, prática por lacuna x frequência, replanejar = recalcular
- **Contexto:** com acerto baixo, as revisões vencidas ocupavam ~70% dos passos e a prática nova sumia (D13).
- **Decisão:** a seção `agenda` do `limiares.yaml` define meta diária (20 questões), tempo por questão (3 min), fração de revisão (30%), teto duro (60%) e máximo por habilidade/dia (5). `review_quota` usa a meta; se o atraso não couber nela dentro do horizonte, sobe o necessário até o teto. O que passa do teto aparece em `adiadas` (nunca é escondido). A prática vai para `frequência da habilidade nas provas importadas x (1 - domínio) / (1 + já alocado)`, em blocos de 3 questões seguidas por habilidade (sem isso, um aluno novo recebia 1 questão de cada uma de 20 habilidades por dia, cada uma com explicação: 160 min). Habilidade com domínio baixo ganha uma entrada de explicação antes da prática. O plano é calculado do estado atual; ao fim do dia fecha-se o dia (marca `feito` pelas tentativas) e refaz-se de amanhã em diante.
- **Consequência:** no banco real com aluno simulado (~40% de acerto), 6 revisões e 14 questões novas por dia (antes ~70% de revisão), as 30 habilidades aparecem na semana, atraso zerado. A sessão aplica a mesma cota (`StudySession.review_quota_left`) e só passa dela quando não há mais nada novo para oferecer.
- **Premissas a calibrar (não vêm de dado):** 20 questões/dia, 3 min/questão, 5 min por explicação, 30%/60%. O peso por frequência é nas 265 questões importadas (varia pouco entre habilidades). A "explicação" hoje é só o texto da Matriz: num dia com várias habilidades novas, o tempo de explicação pode pesar.

## D16. Interface web: FastAPI + uma página de HTML/JavaScript puro (sem HTMX, sem CDN)
- **Contexto:** o produto precisa funcionar offline e na demo hospedada, e o D1 deixou "HTMX ou React" em aberto.
- **Decisão:** a API é FastAPI; a interface é um único `index.html` com JavaScript sem bibliotecas, servido pelo próprio app. Nada é carregado de terceiros (há teste que procura CDN no HTML). Imagens das questões saem de `/imagens/`. O app escuta em 127.0.0.1.
- **Por quê não HTMX:** exigiria baixar e versionar o `htmx.min.js` ou usar CDN (que quebra offline); a interface tem 3 telas e não compensa.
- **Estado:** um aluno por instância. O passo em andamento fica guardado no servidor, então recarregar a página não troca a questão nem pula a explicação. O gabarito só sai depois da resposta (há teste).
- **Modo demonstração (`DEMO_MODE=1` ou `--demo`):** o banco é copiado para a memória, recebe um perfil de aluno de exemplo (4 dias simulados, mesma semente) e nada é gravado em disco (há teste comparando o arquivo antes e depois). `/api/reiniciar` volta ao perfil de exemplo. Não há chave de API nem dado pessoal. A demo hospedada continua dependendo da decisão de licença (P3): imagens de provas só entram se a pesquisa de licença permitir.
- **Dependências:** extra `web` (fastapi, uvicorn); `httpx` entra em `dev` para os testes da API.

## D17. Vídeos: catálogo curado por pessoa, sem minutagem presumida
- **Contexto:** o prompt pede vídeo de fixação com link e minutagem, só de fonte verificada. Procurei canais públicos (UNIVESP, TV Escola): não achei licença publicada que eu possa citar, e a leitura automática da página do YouTube não traz duração, descrição nem licença do vídeo (só título e canal, pelo oEmbed).
- **Decisão:** o catálogo (`config/videos_mt.yaml`) só carrega com `revisado_por` preenchido e minutagem inteira informada por quem assistiu; o carregador recusa tudo (atômico) se faltar licença, URL https, habilidade válida ou se `inicio_s >= fim_s`. A fonte do vídeo guarda a licença que você anotar e o hash do registro "url|título|canal" (o vídeo não é baixado). O link ganha `?t=` do minuto inicial só no YouTube.
- **Consequência:** hoje o catálogo está **vazio** (um candidato anotado em comentário, sem minutagem). O código já mostra vídeo junto da explicação e após erro, escondido quando o navegador está sem internet. Não inventei nenhum vídeo.

## D18. Provão: Matemática só, tempo proporcional ao Edital, nota = % de acertos, sem nota TRI
- **Edital 2023 (item 3.5):** o 2º dia tem 5 h para 2 provas de 45 questões. O provão de Matemática usa o tempo proporcional: `300/90` min por questão (150 min para 45, configurável em `provao:` do `limiares.yaml`). Não é "um dia de Enem" (só há uma área).
- **Modos:** *oficial* (as questões de um ano na ordem original; anuladas já ficam fora do banco), *montado* (45 inéditas, quotas por habilidade proporcionais à frequência nas provas importadas, uma por faixa de dificuldade, ordem embaralhada com semente) e *mini-diagnóstico* (12 questões). Se acabarem as inéditas, completa com repetidas e **avisa**.
- **Medido:** no banco real, a distância de variação total entre a distribuição de habilidades do montado (45) e a de referência é **0,10** (0 = igual). O limite vem do arredondamento de quotas com 30 habilidades e 45 questões.
- **Nota:** porcentagem de acertos. A nota TRI não é reproduzida nem estimada: os `NU_PARAM_B` do Inep vão de -0,4 a 6,3 (média 1,9) e a escala/transformação para a nota não está confirmada; estimar seria inventar. Taxa nacional: indisponível até A1 (o relatório diz isso).
- **Motor:** só respostas marcadas atualizam Elo/BKT (em branco não é evidência); erros entram no caderno; a agenda é replanejada de amanhã em diante.
- **Prontidão (sugestão):** cobertura de pelo menos 70% das habilidades com 3+ tentativas **e** taxa de acerto das últimas 20 respostas dentro de 10 pontos das 20 anteriores. A estabilidade é uma aproximação (não há histórico de domínio); limiares são premissas.

## D19. Provedores e geração: interface única, tudo desligado por padrão, verificação contra o gabarito
- **Provedores:** classes por formato (OpenAI/DeepSeek, Anthropic, Ollama), transporte injetável (testado sem rede). Modelo só no `config/provedores.yaml` (vazio); chave só em variável de ambiente; flag `TUTOR_ENABLE_PROVIDERS=1`; texto de aluno a API exige `consent=True`. Não há chave na tabela `providers`.
- **Geração na montagem:** só questões cujo texto basta (sem figura/gráfico/tabela, com as 5 alternativas em texto): pula as outras sem chamar o modelo. Resposta precisa ser JSON, com `alternativa_correta` = gabarito oficial, explicação das 4 erradas, e nenhuma errada declarada correta; senão, descarta. Grava `origem='gerada'`, modelo, data, trechos usados, `revisada=0`.
- **Limite honesto:** 2020 e 2021 têm alternativas sem texto, e muitas questões dependem de figura; a cobertura será parcial. A verificação garante concordância com o gabarito, **não** a correção do raciocínio: por isso o texto vai rotulado "não revisada" até você revisar (P8).
- **Não executado:** não rodei geração com modelo real (sem chave nem modelo escolhido, P6/P7). Os testes usam um provedor falso.

## D20. Busca: palavras (FTS5) com fonte e recusa; sem classificador nem roteador
- **Decisão:** índice FTS5 sobre habilidades, explicações e questões; radical por prefixo de 6 letras (sem lematizador); só devolve resultado se pelo menos 60% das palavras relevantes da pergunta aparecem no trecho; senão, "não encontrei base" (testado com perguntas fora do assunto).
- **Fora do MVP (cortado, não esquecido):** classificador de tags (scikit-learn) e roteador de especialistas: com uma única área não há o que rotear, e o classificador não teria dado de treino confiável.
- **Aviso:** buscar em enunciados de prova mostra trechos de prova: na demo pública isso depende da licença (P3).

## D21. Docker: imagem mínima com lockfile próprio; build não verificado
- `Dockerfile` (python:3.12-slim, usuário sem privilégios, `requirements-web.lock`, sem instalar o projeto, só `PYTHONPATH`), `docker-compose.yml` (porta só em 127.0.0.1, `./data` como volume, `DEMO_MODE`). O serviço do Docker estava desligado nesta máquina, então **não executei `docker build` nem `docker compose up`** (P16).

## D22. Habilidade compartilhada: rating do aluno = geral + desvio por habilidade
- **Contexto:** o banco real tem ~9 questões por habilidade; o motor foi calibrado com 60. Com cada habilidade começando do zero, o domínio quase não separava fortes de fracos (valores entre 0,15 e 0,23 na simulação) e a primeira questão de um assunto novo ignorava o que o aluno já mostrou em outros.
- **Decisão:** `rating(habilidade) = geral + desvio`. Cada resposta divide o passo do Elo: a fração `peso_habilidade_geral` (0,25) vai para o rating geral e o resto para o desvio da habilidade. O passo total sobre a habilidade tocada não muda, e com peso 0 o comportamento é exatamente o de antes (avaliação do motor idêntica, byte a byte). O geral fica em `student_global` e o desvio em `student_skill.desvio_elo`; bancos antigos são migrados uma vez, sem alterar nenhum rating.
- **Medido** (`eval/multi-habilidade.md`, 30 assuntos × 9 questões, alunos simulados, peso escolhido na semente de calibração e testado em outra): a correlação entre o domínio estimado e o verdadeiro sobe de 0,59 para 0,64 com 70 respostas e de 0,67 para 0,69 com 140 (desvio entre assuntos 0,6); o log-loss das sondas cai de 0,662 para 0,644; o acerto nas 3 primeiras questões de um assunto novo sobe de 0,58 para 0,60 (alvo: 0,60 a 0,70). Com 250 respostas e desvio alto (1,0) o ganho some. O AUC fica igual (0,710 contra 0,711).
- **No banco real simulado** (`eval/avaliacao-sistema.md`): as 30 habilidades passam a ser praticadas em 7 dias (antes 20 a 23), e a correlação entre lacuna e tempo planejado (prática + revisão) fica positiva nos três alunos (0,44, 0,34, 0,39; antes 0,64, 0,10, -0,12).
- **Limite honesto:** é um ganho modesto e simulado. Ranquear assuntos com ~5 respostas cada continua difícil. O encolhimento do desvio (`encolhimento_habilidade`) não ajudou e fica em 0. O simulador de uma habilidade fixa o peso em 0 (`eval/simulator.py`).

## D23. Redação: três camadas, nota por IA só para provedor validado, nada de nota oficial
- **Camada 1 (sem IA):** contagem **estimada** de linhas (`caracteres_por_linha`, premissa de 75) e detecção de cópia dos textos motivadores que o aluno colar (6 ou mais palavras seguidas iguais, sem acento e sem maiúsculas). Alertas de nota zero com as regras da Cartilha (até 7 linhas; cópia sem 8 linhas próprias). O app não tem os textos motivadores de cada prova: só detecta cópia do que o aluno colar.
- **Camada 2 (autoavaliação):** o aluno escolhe o nível de cada competência lendo o texto oficial (`config/redacao_criterios.yaml`, gerado da Cartilha por `scripts/import_redacao_criterios.py`); o app soma. Não é nota oficial.
- **Camada 3 (IA opcional):** duas leituras independentes (dois prompts separados, com os critérios oficiais), nota = média por competência e total; se divergirem pelos limiares da Cartilha, mostra faixa e "confiança baixa". Citações de trechos que não existem no texto são descartadas; resposta fora da escala (0, 40, ... 200) é erro, não palpite.
- **Salvaguardas:** (a) a nota só aparece para provedor com `validado_redacao=1`, que `scripts/validate_essay_provider.py` só concede com 10 ou mais redações de nota oficial, 3 ou mais notas totais diferentes e erro médio de até 40 pontos por competência; sem validação, só feedback; (b) aviso fixo "Nota estimada por IA, não é a nota do Inep; leve a redação a um professor"; (c) texto a uma API só com consentimento marcado; (d) no modo demonstração a IA fica desligada e nada é salvo; (e) fora da demo, o texto é salvo só no banco local.
- **Não executado e não validado:** nenhum provedor real foi chamado nem validado (sem chave, sem modelo, e sem conjunto de redações com notas oficiais variadas: a Cartilha só traz redações nota 1.000). Testes usam provedor falso. Reforçada em D24.

## D24. Redação reforçada com as orientações da Cartilha; manuais dos corretores NÃO usados
- **Achado:** os seis manuais do Inep (Competências 1 a 5 e "Situações que levam à nota zero") são o material de **capacitação dos corretores** (FGV) e dizem na página 2 que o conteúdo "é sigiloso e não pode ser divulgado, distribuído, impresso ou utilizado para qualquer outra finalidade" fora do curso. O plano original (prompt, seção 8) era usá-los como base recuperada das leituras por IA. Isso significaria copiar o conteúdo para o repositório, mostrá-lo ao aluno e enviá-lo a APIs de terceiros.
- **Decisão:** não usar nem reproduzir nada deles. Eles estarem num endereço público do Inep não revoga o aviso, e a decisão jurídica não é minha nem sua sem consultar o Inep. Se o Inep autorizar por escrito, a base pode ser ampliada (P24).
- **O que entrou no lugar (só da Cartilha, que permite reprodução citando a fonte):**
  1. as orientações oficiais por competência (trechos escolhidos por palavras-chave, em ordem, até 2.200 caracteres) entram no prompt das duas leituras e aparecem no app como "Pontos de atenção";
  2. as **12 situações oficiais de nota zero**: o aluno marca as que se aplicam na autoavaliação (o app avisa que a banca zeraria a redação, sem decidir), e a IA só pode apontar as que um texto digitado permite avaliar (1, 2, 7, 8, 9 e 10; as de extensão e cópia o programa mede, e as demais dependem da folha manuscrita). Citações da IA que não estão no texto são removidas;
  3. a **regra do tangenciamento** (Competências 2, 3 e 5 não passam de 40 pontos): aplicada em código na autoavaliação e em cada leitura da IA, sem confiar que o modelo a respeite.
- **Consequência:** a IA recebe menos conteúdo que o previsto (as explicações da Cartilha, não os manuais). A qualidade disso é **desconhecida** até validar um provedor com redações de nota oficial variada (P21, P22).

## D25. Taxa de acerto nacional e distribuição das alternativas, lidas em fluxo dos microdados
- **Contexto:** o feedback nível 1 do prompt pede "porcentagem de participantes que marcou cada alternativa" e o provão pede comparar com a taxa nacional. O arquivo de resultados tem 1,4 a 2,0 GB por ano.
- **Decisão:** ler o CSV em fluxo do ZIP remoto (blocos de 8 MB, memória limitada, tentativas ao falhar a conexão) e gravar só totais por prova e questão. 2025 usa Deflate64, que o `zipfile` do Python não lê: `inflate64` entra no extra `ingest` (a instalação com `zipfile-deflate64` falhou por falta de compilador). Nenhum dado de participante é guardado.
- **Resultado:** 265 de 265 questões com taxa e distribuição (taxa média de acerto por ano entre 28,8% e 32,6%). Correlação -0,785 com a dificuldade oficial. O gabarito é a alternativa mais marcada em 151 de 265 questões: nas outras, algum distrator atrai mais gente que a resposta certa.
- **Uso:** feedback nível 1 mostra a porcentagem por alternativa e o acerto nacional; o relatório do provão compara com a taxa nacional das questões. O **Elo inicial continua vindo de `b`** (não da taxa): a taxa depende de quem fez a prova, e a correlação alta mostra que as duas medidas dizem quase o mesmo. Não testei a troca no simulador.
- **Limites:** só quem fez a mesma versão (caderno) da prova entra; "em branco" e "dupla marcação" ficam juntos; participantes não são uma amostra aleatória de alunos.

## D26. Licença das provas: o que se sabe, e a regra enquanto não houver confirmação do Inep
- **Fatos confirmados em 17/12/2026:** as páginas do Inep (Enem, provas e gabaritos, microdados, dados abertos) dizem, no rodapé, "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada" (CC BY-ND 3.0). Nenhum PDF de prova ou gabarito (2020 a 2025) e nenhum Leia-me traz aviso de licença. Detalhes e fontes em `projeto/08-relatorios/pesquisa-licenca.md`.
- **Dúvidas que eu não resolvo:** se a licença do site vale para os PDFs e microdados; se um recorte de questão é "adaptação" (a licença proíbe adaptações); quem detém os direitos de textos e imagens de terceiros dentro das questões.
- **Regra do projeto até haver resposta do Inep:** (1) nada de PDFs, imagens, texto de questões nem banco no repositório público; (2) a demo pública e o vídeo **não mostram imagens de questões** sem a confirmação; (3) o texto de questões só vai a uma API de IA com `--confirmo-envio`; (4) o app local continua usando os arquivos que o próprio usuário baixa.
- **Próximo passo:** o Rodrigo envia (ou não) o pedido de `pedido-autorizacao-inep.md` e escolhe a opção da demo (P3, P25). A opção B (demo sem imagens) só será construída depois dessa escolha.
- **Não é parecer jurídico.**

## D27. Modo "sem imagens de questões" e banco público sem texto de prova (opção B da demo)
- **Contexto:** a licença das provas está em aberto (D26) e o Inep dificilmente responde antes de segunda. A demo hospedada precisa existir sem depender disso.
- **O que foi construído (não é uma decisão de usá-lo: essa é do Rodrigo, P3/P25):**
  1. `DEMO_NO_IMAGES=1` (ou `--sem-imagens`): a rota de imagens deixa de existir, as telas mostram "Enem ANO, questão N" com **link para a prova original no site do Inep**, o feedback e a busca não trazem texto de questão nem explicações geradas (derivam do texto). Habilidades, agenda, domínio, provão, redação, estatísticas e relatórios funcionam igual.
  2. `scripts/build_demo_db.py` gera `data/db/demo.db`: o mesmo banco com `enunciado`, `alternativas` e `imagem_path` esvaziados, sem índice de busca, sem explicações geradas e sem estado de aluno. A função confere, no arquivo final, que nenhum enunciado original sobrou (503 KB caem para 238 KB). Mantém o que é fato ou nosso: gabarito, ano, número, habilidade oficial, dificuldade, taxa de acerto e distribuição das alternativas.
- **Como publicar:** `DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db` (o `docker-compose.yml` já aceita essas variáveis).
- **Limites:** o aluno precisa abrir o PDF do Inep em outra aba para ler a questão, o que enfraquece a experiência. O gabarito e as estatísticas por alternativa continuam no banco público: são fatos derivados dos arquivos do Inep, com risco que considero baixo, mas não é parecer jurídico. A pasta `data/images` não deve ir para a hospedagem.
