# Plano: Tutor adaptativo para o Enem (MVP)

**Versão:** 0.1 · **Data:** 17/12/2026 · **Status:** Rascunho · **Aprovador:** Rodrigo

> **Desvio do método (registrado):** com prazo de 21/12/2026, as fases 1 a 4 (descoberta, escopo, requisitos, desenho) ficam **consolidadas** neste plano e no [prompt inicial](../01-descoberta/referencias/prompt-inicial.md), que já contém problema, requisitos e desenho. Os IDs de requisito e os ADRs serão criados à medida que cada fatia for executada. Os portões continuam: nada é dado como pronto sem evidência.

## Escopo: tudo, em ordem de prioridade
Rodrigo decidiu tentar entregar o escopo completo do prompt, por partes. Se o tempo acabar, o corte acontece de baixo para cima.

| Prioridade | Conteúdo | Observação |
|---|---|---|
| **P1: núcleo (a demo depende disto)** | Esquema do banco, validador de fonte, Matriz como habilidades, um ano de prova importado, motor Elo + BKT + SM-2 + política, simulador com comparação, sessão adaptativa offline, explicação com fonte, feedback níveis 1 e 2, teste de offline | Sem isto não há projeto |
| **P2: produto completo** | Agenda dinâmica, caderno de erros, painel de evolução, DEMO_MODE, README, Dockerfile e docker-compose, FONTES.md e DECISOES.md | Torna a apresentação convincente |
| **P3: diferenciais** | Provão (oficial e montado) com relatório, interface de provedores, geração na montagem com verificação e rótulos, catálogo de vídeos, relatório com números | |
| **P4: se sobrar tempo** | Redação (contagem, cópia, autoavaliação, IA opcional), classificador de tags e busca (FTS5), ablation, demo hospedada, vídeo | Cada item é independente e pode ser cortado sem quebrar o resto |

## Cronograma (cada dia termina com um ponto de verificação)
| Dia | Meta | Evidência de pronto |
|---|---|---|
| Qui 17/12 (noite) | Fatia 1: esqueleto do repositório, esquema SQLite, validador de fonte, FONTES.md com a checagem de licença | `pytest` passa; validador bloqueia registro sem fonte |
| Sex 18/12 | Fatia 2: Matriz importada como habilidades, um ano de prova importado, grafo de pré-requisitos (revisado por Rodrigo); Fatia 3: motor com testes primeiro e simulador | Validador em 100%; testes do motor passam; primeira comparação com a regra por nível |
| Sáb 19/12 | Fatia 4: sessão adaptativa, explicações com fonte, feedback 1 e 2, agenda, interface web, teste de offline | Sessão completa com a rede desligada |
| Dom 20/12 | Fatia 5: provão, provedores, geração na montagem, DEMO_MODE, Docker, README | Testes passam com e sem provedor; `docker compose up` sobe a demo |
| Seg 21/12 (manhã) | Fatia 6: relatório com números, demo hospedada, vídeo, itens de P4 que couberem | Relatório final aprovado; links publicados |

## Fatia 1 (próxima)
- [x] T001 [H1] Esqueleto: `pyproject.toml`, `src/tutor/`, `tests/`, `config/`, `.gitignore` (inclui `data/raw`, `data/db`, chaves). Python 3.12 fixado, `requirements.lock` gerado.
- [x] T002 [H1] Esquema SQLite (15 tabelas do prompt, seção 14) com `CREATE IF NOT EXISTS`, chaves estrangeiras ligadas
- [x] T003 [H1] Validador de fonte e de metadados de geração, mais travas no banco (testes primeiro). Evidência: `pytest` com 46 testes passando em 17/12/2026
- [~] T004 [H1] `FONTES.md` criado com links, citação da licença CC BY-ND 3.0 e pendências. **Parcial:** a frase da licença veio de leitura automatizada, o Leia-me dos microdados não foi lido e os links diretos dos PDFs de provas não foram confirmados. Rodrigo precisa conferir.
- [x] T005 [H1] `DECISOES.md` com D1 a D5 (stack, Python 3.12, travas em duas camadas, metadados no repositório, idiomas)

## Fatia 2 (feita em 17/12/2026, exceto o grafo de pré-requisitos)
- [x] T006 [H2] Habilidades de Matemática (H1 a H30, 7 competências) extraídas da Matriz e gravadas com fonte. A licença da própria Matriz permite reprodução citando a fonte (lido na p. 4 do PDF).
- [x] T007 [H2] Leitor de ZIP remoto por faixas de bytes (3 MB trafegados em vez de 549 MB) e `scripts/fetch_inep.py`
- [x] T008 [H2] Importação do Enem 2023, 2º dia, caderno 5: **44 questões de Matemática** com imagem, alternativas, habilidade oficial (ITENS_PROVA), gabarito conferido contra o Inep e parâmetros TRI. Questão 177 (anulada) fora; item 170 sem parâmetros.
- [ ] T009 [H2] **Grafo de pré-requisitos: depende do Rodrigo.** Modelo em `config/prerequisitos_mt.yaml`; a carga recusa o arquivo sem `revisado_por`. Sem ele, o motor funciona com todas as habilidades liberadas.
- [ ] T010 [H2] Taxa de acerto por item e distribuição das alternativas (arquivo de resultados de 1,7 GB, em fluxo). Até lá, o Elo inicial pode usar o parâmetro `b` do Inep.

Evidência: 70 testes passando (inclui testes com os PDFs reais), varredura visual das imagens (questões que atravessam colunas e páginas de coluna única corrigidas).

## Fatia 3 (feita em 17/12/2026)
- [x] T011 [H3] Elo, BKT, SM-2 (interface `Scheduler`), política e configuração validada, testes primeiro
- [x] T012 [H3] Tutor adaptativo em memória e simulador de alunos com comparação contra regra por nível
- [x] T013 [H3] Calibração (semente 1) e avaliação (semente 2026), relatório em `projeto/07-qualidade/avaliacao-motor.md`
- [x] Achado: BKT sozinho gera domínio falso; correção D9 (mínimo entre BKT e Elo). Ablation do portão incluído.
- [x] T014 [H3] **Importados 2020 a 2025** (265 questões, 5 a 12 por habilidade, média 8,8). Importador generalizado: layout detectado por PDF, prova escolhida por gabarito e cor. 140 testes.
- [x] T015 [H3] Limiar 0,80 adotado pelo Rodrigo (D14)
Evidência: 127 testes passando.

## Fatia 4 (em andamento)
- [x] T014 Banco com 6 anos (acima)
- [x] T016 [H4] Camada de sessão (`src/tutor/session.py`): estado do aluno, tentativas e caderno de erros no banco; feedback nível 1; teste com **rede desligada**; verificada contra o banco real (265 questões). 154 testes.
- [x] T017 [H4] Agenda dinâmica (`src/tutor/agenda.py`, `scripts/plan.py`): 7 dias, replaneja ao fim do dia, **cota diária de revisões** (D15), prática por lacuna x frequência, explicação antes da prática, atraso fora do teto reportado. Verificada no banco real. 171 testes.
- [x] T018 [H4] Explicação com fonte (texto da Matriz, citado) e catálogo de vídeos: carregador validado (`knowledge/videos.py`, `scripts/load_videos.py`), vídeos na explicação e após erro. **Catálogo vazio: depende da curadoria do Rodrigo (P14, D17)**
- [x] T019 [H4] Interface web local (`src/tutor/web/`, `scripts/serve.py`): estudar, plano, domínio, feedback nível 1, modo demonstração (D16). 198 testes. **Falta conferência visual no navegador (P15)**

## Fatia 5 (feita em 17/12/2026, com ressalvas)
- [x] T020 [H5] Edital 2023 lido (tempo do dia de prova) e registrado em FONTES.md (A2)
- [x] T021 [H5] Provão (`src/tutor/exam.py`): oficial, montado, diagnóstico; cronômetro; relatório por habilidade; atualiza o motor; replaneja a agenda; sugestão por prontidão. Distância de distribuição medida: 0,10
- [x] T022 [H5] Interface de provedores (`src/tutor/providers/`, `config/provedores.yaml`) e geração na montagem com verificação (`src/tutor/generation.py`, `scripts/generate_explanations.py`); feedback nível 4 rotulado. **Não executada com modelo real** (D19)
- [x] T023 [H5] Busca FTS5 com fonte e recusa (D20); abas Provão e Buscar na interface
- [~] T024 [H5] Dockerfile, docker-compose e lockfile de runtime prontos; **build não verificado** (Docker desligado), P16
- [x] T025 [H5] README completo
- [ ] Cortados (P4, independentes): classificador de tags e roteador, redação, ablation de componentes
Evidência: 252 testes passando.

## Fatia 6 (17/12/2026, com ressalvas)
- [x] T026 [H6] Avaliação do sistema no banco real (`eval/eval_system.py`): fontes, agenda com e sem teto, provão montado, busca. Resultado em `eval/results/avaliacao-sistema.md`
- [x] T027 [H6] Ablation do que o simulador mede: só BKT, só Elo (novo), sem portão. Não medidos (e dito): revisão espaçada, pré-requisitos, explicações geradas
- [x] T028 [H6] Relatório final (`projeto/08-relatorios/relatorio-final.md`) e roteiro da demonstração
- [x] T028b [H7] Verificação (`07-qualidade/verificacao.md`), testes de higiene do repositório, registro de mudanças
- [ ] T029 [H6] Demo hospedada: **bloqueada** por P3 (licença) e P5 (hospedagem); checklist em `08-relatorios/demo-hospedada.md`
- [ ] T030 [H6] Vídeo: **depende da gravação sua**; roteiro pronto
- [ ] Cortada: redação
Evidência: 253 testes.

## Extensões da Fatia 6 (17/12/2026)
- [x] T031 Habilidade compartilhada (D22): rating = geral + desvio; peso 0,25 calibrado em `eval/multiskill.py`; persistência com migração; peso 0 reproduz o motor antigo. 12 testes
- [x] T032 Redação (D23): critérios oficiais extraídos da Cartilha; linhas e cópia; autoavaliação; IA com duas leituras, validação de provedor e aviso fixo; aba na interface. 39 testes. **IA nunca executada com modelo real**
Evidência: 296 testes.

## Riscos principais
| ID | Risco | Mitigação |
|---|---|---|
| R1 | Escopo completo em 4 dias | Prioridades P1 a P4; cortar de baixo para cima; fatias que entregam valor sozinhas |
| R2 | Extração de PDF do Inep com erros (imagens, fórmulas, colunas) | Guardar a imagem de cada questão; revisão manual de uma amostra; um ano só |
| R3 | Licença do Inep impede empacotar questões | Repositório guarda só metadados e script de download; demo usa o banco local |
| R4 | Grafo de pré-requisitos depende de revisão manual do Rodrigo (**ainda em aberto**) | Modelo pronto em `config/prerequisitos_mt.yaml` (30 habilidades); Rodrigo revisa em uma sessão curta |
| R6 | Banco real com 1 a 2 itens por habilidade deixa o motor sem o que selecionar | Importar vários anos (T014) antes da sessão adaptativa; o relatório já registra o limite |
| R5 | Python 3.14 pode não ter pacotes prontos (PyMuPDF, scikit-learn) | **Resolvido:** Python 3.12 fixado (D2) |

## Commits
Rodrigo faz commit e push manualmente. Ao fim de cada fatia entrego a mensagem de commit pronta.

## Aprovação
| Item | Aprovado por | Data |
|---|---|---|
| Plano 0.1 | | |
