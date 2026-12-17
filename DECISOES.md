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
