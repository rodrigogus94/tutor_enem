# Verificação e entrega (Fase 7): Tutor adaptativo para o Enem (MVP)

**Data:** 17/12/2026 · **Versão:** 1.0 (rascunho para o aceite do Rodrigo) · **Estado dos testes:** 675 passam (`python -m pytest -q`)

> **Portão da fase:** "critérios de aceite do MVP cumpridos **e demonstrados**". Resultado: **cumpridos por teste e medição; NÃO demonstrados**, porque a interface não foi aberta em navegador, o Docker não foi construído e não houve demonstração gravada. O aceite depende do Rodrigo (P15, P16, vídeo). O que falta está na seção 6.

## 1. Aceite por fase do prompt (seção 16)
| Fase do prompt | Critério de aceite | Resultado | Evidência |
|---|---|---|---|
| 0: repositório, esquema, validador, Matriz e uma prova | Validador em 100% e FONTES.md preenchido | **Cumprido** (e ampliado: 6 anos, 265 questões) | `eval/results/avaliacao-sistema.md`: 19 fontes, 0 inválidas, 265/265 questões e 30/30 habilidades com fonte; `FONTES.md`; `tests/test_validator.py` (33), `test_db.py`, `test_matriz.py`, `test_exam_import.py` |
| 1: motor com testes primeiro e simulador | Testes passando e primeira comparação com a regra por nível | **Cumprido** | `tests/test_engine_*`, `test_adaptive_tutor.py`, `test_simulator.py`; `eval/results/comparacao-motor.md` |
| 2: explicações com fonte, vídeos, sessão, agenda, offline | Sessão completa sem internet | **Cumprido, com ressalva nos vídeos** (carregador pronto, catálogo vazio) | `tests/test_session.py::test_full_session_runs_with_the_network_disabled`, `test_web.py::test_whole_flow_works_with_network_disabled`, `test_agenda.py`, `test_videos.py` |
| 3: provedores, geração na montagem com verificação e rótulos, IA leve, tudo atrás de flag | Testes passam com e sem provedor | **Cumprido em parte:** provedores e geração verificada (testados com provedor falso e transporte falso); **IA leve embarcada (classificador, roteador) não feita**; busca FTS5 feita | `tests/test_providers.py`, `test_generation.py`, `test_search.py`; DECISOES D19, D20 |
| 4: provão, redação com IA, ablation, relatório, README, Dockerfile, DEMO_MODE, demo hospedada, roteiro | (lista de entregas) | **Em parte:** provão, redação (IA sem execução real), ablation parcial, relatório, README, Dockerfile (sem build), DEMO_MODE e roteiro **feitos**; **demo hospedada não feita** | `tests/test_exam.py`, `test_essay.py`, `eval/results/`, `relatorio-final.md`, `roteiro-demonstracao.md` |

## 2. Princípios do prompt (seção 2) e como cada um é verificado
| Princípio | Resultado | Evidência |
|---|---|---|
| 1. Sem fonte, não entra (validador bloqueia) | Cumprido | Trava no banco e no validador (`test_validator.py`, `test_db.py`); 100% medido em `avaliacao-sistema.md` |
| 2. Conteúdo gerado só com base, verificado e rotulado | Cumprido no código; **nada gerado existe no banco hoje** | `test_generation.py`: descarta se contradiz o gabarito; rótulo "não revisada" (`test_web.py`) |
| 3. Offline e sem GPU, produto completo sem IA generativa | Cumprido | testes com rede bloqueada em sessão, provão e API; `test_repo_hygiene.py`: só 2 módulos importam rede (montagem e provedores) |
| 4. Determinístico antes de generativo | Cumprido | motor, agenda e provão são código; testes de determinismo (`test_session`, `test_agenda`, `test_exam`) |
| 5. Progressão gradual (domínio + pré-requisitos) | **Parcial:** domínio sim; pré-requisitos **vazios** (todas liberadas, D14) | `test_engine_spaced_policy.py`, `test_prereqs.py` |
| 6. Uso individual e local | Cumprido | SQLite local, sem conta; interface em 127.0.0.1 |
| 7. Provedor intercambiável, chave só no dispositivo, consentimento | Cumprido no código; **nenhum provedor real executado** | `test_providers.py`, `test_essay.py` (consentimento), `test_repo_hygiene.py` (sem chaves) |
| 8. Nunca inventar URL, texto, parâmetro, licença ou resultado | Cumprido pelo que se sabe | itens não verificados estão marcados (FONTES.md); vídeo sem minutagem não entrou |
| 9. Seguro por padrão (ficha, princípio 5) | Cumprido para o uso local; revisão e endurecimento em 18/12 (D28) | `tests/test_web_security.py` (10 testes), CSP sem script em linha conferida no navegador, `pip-audit` sem vulnerabilidades conhecidas nas versões fixas; **sem teste de invasão nem revisão de terceiros** |


## 3. Entregas da ficha (seção 6) e do prompt (seção 17)
| Entrega | Resultado | Evidência / o que falta |
|---|---|---|
| Repositório com README, instalação, Dockerfile, testes (inclui offline) | **Pronto para publicar**, faltam: licença do código (P4), licença das provas (P2/P3) | `README.md`, `Dockerfile`, `test_repo_hygiene.py` (dependências fixas, sem scripts de instalação, sem telemetria, sem segredo) |
| Lockfile | Cumprido | `requirements-web.lock` (runtime) e `requirements.lock` (desenvolvimento), todas as versões com `==` |
| Demo hospedada em DEMO_MODE | **Não feita** | Bloqueada por P3 (licença das imagens) e P5 (hospedagem); ver `08-relatorios/demo-hospedada.md` |
| Vídeo de 3 a 5 minutos com corte de internet | **Não feito** | Só o Rodrigo grava; roteiro pronto |
| Relatório com números | **Feito** (rascunho 1.0) | `08-relatorios/relatorio-final.md`; aprovação pendente |
| FONTES.md e DECISOES.md | Cumprido | 23 decisões; fontes com hash e data de acesso |

## 4. Resultados medidos (resumo; detalhes no relatório final)
Todos em **alunos simulados**: nenhum aluno real participou.
- Motor contra a regra por nível: precisão da declaração de domínio 0,88 a 1,00 contra 0,26 a 0,29; ablation: só BKT declara com precisão 0,00 e só Elo iguala o motor.
- Agenda: teto de revisões reduz a parcela de revisão de 71% para 28%; 30/30 habilidades cobertas em 7 dias; todas as revisões do horizonte entram no plano.
- Habilidade compartilhada: ganho modesto (D22). Provão montado: distância de distribuição 0,10. Busca: 43/43 resultados com fonte; 13/15 recusas fora do tema.

## 5. Testes por área (474)
A soma por área abaixo é de uma contagem anterior; desde então entraram os testes de segurança da API (D28), de higiene do repositório e do **site de aulas** (23 do conteúdo e 15 do site PHP, D29). O total vale o `pytest` de hoje.
Importação e validador: 33 + 13 + 7 + 6 + 2 + 22 = 83 · Motor e simulador: 14 + 18 + 14 + 14 + 12 = 72 · Sessão, agenda, provão: 12 + 18 + 15 = 45 · Busca, vídeos, geração, provedores: 10 + 13 + 13 + 12 = 48 · Redação: 37 · Interface web: 25 · Higiene do repositório: 10 · Demo pública sem imagens: 11.

## 6. O que NÃO foi verificado (e por quê)
| Item | Por quê | Quem resolve |
|---|---|---|
| Aparência e uso real da interface (celular e desktop) | Sem navegador disponível na execução | Rodrigo (P15) |
| Os 72 vídeos do site de aulas | Os 42 primeiros foram assistidos e aprovados pelo Rodrigo em 18/12/2026; **os 30 acrescentados em 19/12 não foram assistidos** (só oEmbed). Os textos de apoio dos 36 assuntos foram escritos por IA e não foram revisados. **Não** revisados por um professor; sem duração; sem licença de reuso conhecida (só o player oficial é incorporado) | Opcional: professor (P26) |
| Geração de explicações com modelo real; correção de redação por IA; validação de provedor | Sem chave, sem modelo escolhido, sem redações com notas oficiais variadas | Rodrigo (P17, P21, P22) |
| Licença das provas do Inep (e, por isso, o que a demo pública pode mostrar) | **Pesquisa feita** (`pesquisa-licenca.md`): CC BY-ND 3.0 confirmada para o site; sem aviso nos PDFs; aplicação a recortes de questões em aberto | Rodrigo (P3, P25) |
| Aprendizagem de alunos reais | Nenhum piloto | Rodrigo |
| Imagens das questões dos 6 anos (varredura visual completa) | Conferi uma amostra; a questão 180 só apareceu olhando | Rodrigo (P12) |
| Revisão espaçada, pré-requisitos e explicações geradas como componentes (ablation) | Simulador sem esquecimento; grafo vazio; nada gerado | Futuro |
| Estimativa de linhas da redação (75 caracteres por linha) | Premissa minha | Rodrigo (P23) |
| ~~Taxa de acerto nacional por questão~~ | **Feito** (A1, D25): 265/265 questões, alinhamento conferido (correlação -0,785 com a dificuldade oficial) | |

## 7. Como reproduzir esta verificação
```bash
python -m pytest -q                 # 474 testes
python -m eval.run_comparison       # motor contra a regra por nível e ablation (~1 min)
python -m eval.eval_system          # fontes, agenda, provão e busca no banco real (precisa de data/db/tutor.db)
python -m eval.multiskill           # habilidade compartilhada (~6 min)
python scripts/serve.py --demo      # abrir a interface e seguir o roteiro de testes de pendencias.md
```

## 8. Aceite
| Item | Decisão | Quem | Data |
|---|---|---|---|
| Fase 7: verificação | [ ] aceita [ ] aceita com ressalvas [ ] não aceita | Rodrigo | |
