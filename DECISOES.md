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
- **Consequência:** `config/limiares.yaml` segue com 0,85. Trocar é mudar uma linha.

## D11. Avaliação com itens-sonda
- **Contexto:** o seletor iguala a P(acerto) dos itens servidos, então AUC medido só neles não discrimina.
- **Decisão:** relatar as duas medidas: nos itens servidos (como pede o prompt) e em sondas aleatórias, que não alteram o aluno nem o sistema (há teste para isso).
