# Relatório final: Tutor adaptativo para o Enem (MVP)

**Código:** 2026-001 · **Período:** 17/12/2026 a 17/12/2026 (fatias 1 a 6) · **Versão:** 1.0 (rascunho para aprovação) · **Autor:** Claude, com Rodrigo · **Aprovador:** Rodrigo

> Escrito para: avaliadores técnicos da vaga, que querem ver rigor, engenharia e honestidade sobre os limites. Dados de `eval/results/` e `projeto/07-qualidade/`; tudo o que não foi medido está dito.

## 1. Resumo executivo
Um tutor de Matemática para o Enem, com 265 questões reais (2020 a 2025), 30 habilidades da Matriz, motor adaptativo (Elo + BKT + SM-2), sessão, agenda de 7 dias, provão cronometrado, busca com fonte e recusa, interface web e modo demonstração, redação com autoavaliação e IA opcional, tudo offline e coberto por 474 testes. **Resultado principal:** em alunos simulados, o motor declara domínio com precisão de 0,88 a 1,00 (a regra por nível mais simples acerta 0,26 a 0,29). **Ressalvas importantes:** nenhum aluno real usou o sistema; o motor foi calibrado com 60 questões por habilidade e o banco real tem ~9 (um modelo de habilidade compartilhada mitigou o problema, com ganho modesto); a correção de redação por IA nunca foi executada com modelo real nem validada; a licença das provas do Inep ainda não foi confirmada (por isso não há demo hospedada); o build do Docker e a geração com modelo real não foram executados. **Recomendação:** confirmar a licença, curar os vídeos, preencher os pré-requisitos e fazer um piloto com alunos reais antes de qualquer afirmação sobre aprendizagem.

## 2. Objetivo e escopo
- **Objetivo (ficha):** entregar até 21/12/2026 um MVP de tutor individual, offline, com fonte oficial citada, demonstrável (demo hospedada, repositório público, vídeo) e medido em números.
- **Dentro:** Matemática; importação de provas com validador de fonte; motor; sessão; agenda; provão; feedback em quatro níveis; busca; provedores opcionais com geração na montagem; interface web; modo demonstração; Docker; documentação.
- **Fora (decidido):** outras áreas de conhecimento; classificador de tags e roteador de especialistas (com uma área não há o que rotear); nota TRI; vídeo gravado e demo hospedada (dependem de decisões e gravação suas).

## 3. O que foi entregue
| Entrega | Status | Evidência |
|---|---|---|
| Esquema SQLite, validador de fonte (trava em duas camadas) | Entregue | `tests/test_validator.py`, `test_db.py` |
| Habilidades da Matriz (30, com texto citado) | Entregue | `tests/test_matriz.py`, FONTES.md |
| Importação de provas 2020 a 2025 (265 questões, imagem, habilidade oficial, gabarito conferido) | Entregue | `tests/test_exam_import.py` (um teste por ano) |
| Motor Elo + BKT + SM-2 + política, limiares em arquivo | Entregue | `tests/test_engine_*`, `eval/` |
| Sessão (caderno de erros, feedback níveis 1, 2 e 4) | Entregue | `tests/test_session.py` (inclui rede bloqueada) |
| Agenda de 7 dias com teto de revisões | Entregue | `tests/test_agenda.py`, `avaliacao-sistema.md` |
| Provão (oficial, montado, diagnóstico) e relatório | Entregue | `tests/test_exam.py` |
| Busca FTS5 com fonte e recusa | Entregue | `tests/test_search.py` |
| Interface web local e modo demonstração | Entregue; **layout não conferido em navegador** | `tests/test_web.py` |
| Provedores de geração e geração verificada na montagem | Entregue; **nunca executada com modelo real** | `tests/test_providers.py`, `test_generation.py` |
| Catálogo de vídeos | Parcial: carregador pronto, catálogo **vazio** | `tests/test_videos.py` |
| Site de aulas em PHP (`site/`): 72 vídeos e 36 assuntos por área > assunto, progresso, painel ligado ao app | Feito; 42 vídeos assistidos e aprovados pelo autor e 30 ainda sem revisão (nenhum por um professor), textos de apoio escritos por IA e sem revisão, sem duração (D29, P26) | `tests/test_site.py`, `tests/test_site_seed.py`, `site/testes/teste-crud.sh` |
| Dockerfile e compose | Parcial: o app local ainda não foi buildado; o pacote de hospedagem `deploy/` (site, IA e Tailscale) foi buildado e testado em contêineres, sem a chave real do Tailscale (D38) | `Dockerfile`, `docker-compose.yml`, `deploy/`, `tests/test_deploy_files.py` |
| Habilidade compartilhada (rating geral + desvio por habilidade) | Entregue; ganho modesto e simulado | `tests/test_shared_ability.py`, `eval/results/multi-habilidade.md` |
| Redação: linhas e cópia, autoavaliação com critérios oficiais, IA com duas leituras e validação de provedor | Entregue; **IA nunca executada com modelo real, nenhum provedor validado** | `tests/test_essay.py`, `config/redacao_criterios.yaml` |
| Pré-requisitos entre habilidades | Não feita (depende de você; todas liberadas) | `config/prerequisitos_mt.yaml` |
| Demo hospedada, vídeo de demonstração | Não feitas (licença e hospedagem pendentes) | roteiro em `roteiro-demonstracao.md` |
| Roteador de área e assunto (IA leve), especialistas por assunto com RAG, chat de dúvidas e feedback de erro por IA, respostas salvas por área | **Entregue depois (D37, 19/12/2026)**: roteador 91% no assunto em 108 perguntas escritas pelo autor; uma chamada real ao DeepSeek; qualidade das respostas não revisada por professor; conta própria (OpenRouter) não testada com o serviço real | `tests/test_ai.py`, `tests/test_site_ia.py`, `eval/results/ia-orquestrador.md` |
| Segurança da IA: guardrails contra injeção de prompt, escopo só de estudo, conferência da saída | **Entregue (D39, 19/12/2026)**: regras em `config/ai_regras.yaml`; 59 de 59 ataques conhecidos bloqueados, mas só 2 de 15 de um lote novo na camada de entrada; com o modelo real, 0 de 18 pedidos misturados obedecidos e 43 de 46 perguntas de estudo ainda respondidas; todos os ataques foram escritos pelo autor, sem teste por terceiros | `eval/results/ia-seguranca.md`, DECISOES.md D39 |
| Nota TRI, classificador treinado com aprendizado de máquina | Não feitos (o roteador é um TF-IDF, não uma rede neural) | DECISOES.md D18, D37 |

## 4. Resultados contra as metas
Todos os números vêm de **alunos simulados** (300 por cenário, semente de avaliação 2026, calibração em outra semente).

| Métrica (meta do prompt) | Linha de base | Resultado | Atingiu? |
|---|---|---|---|
| Declarar domínio com poucos falsos positivos (precisão) | Regra por nível: 0,29 (uniforme), 0,26 (zpd) | Motor limiar 0,80: **0,90** e **0,88**; limiar 0,85: 1,00 | Sim |
| Declarar domínio quando existe (revocação) | Regra por nível: 0,32 / 0,28 | Motor 0,80: **0,62 / 0,63**; 0,85: 0,34 / 0,31 | Sim (com 0,80) |
| Questões até declarar (mediana) | Regra por nível: 40 / 42 | Motor: 50 / 51 | **Não** (mais lento, porém preciso) |
| Erro do domínio estimado (Brier, menor é melhor) | Regra por nível: 0,233 / 0,226 | Motor: 0,206 / 0,232 | Melhor no uniforme; ligeiramente pior no zpd |
| Previsão da próxima resposta, itens sorteados (AUC) | Regra por nível: 0,69 | Motor (Elo): **0,76** | Sim |
| Itens com fonte, medido pelo validador | 100% | **265/265** questões e 30/30 habilidades; 19 fontes, 0 inválidas | Sim |
| Licença das questões confirmada | n/a | **0/265 confirmadas** ("A CONFIRMAR") | **Não** |
| Agenda: nenhuma revisão vencida do horizonte sem entrada no plano | 100% | 100% nas 6 simulações (ex.: 65/65) | Sim |
| Agenda: habilidades fracas recebem mais tempo | correlação > 0 | Positiva nos 3 alunos simulados: **0,44 / 0,34 / 0,39** (prática + revisão); só prática: -0,16 / 0,25 / 0,15. Antes da habilidade compartilhada: 0,64 / 0,10 / -0,12 | Sim, com ressalva |
| Habilidade compartilhada melhora a resolução do domínio | correlação do domínio com o verdadeiro, independente | 70 respostas: 0,59 → 0,64; 140: 0,67 → 0,69; log-loss das sondas 0,662 → 0,644; AUC igual (0,710 contra 0,711); com 250 respostas e desvio alto, o ganho some | Sim, modesto |
| Cobertura de habilidades em 7 dias de estudo simulado | 30 de 30 | 30/30 (antes 20 a 23) | Sim |
| Provão montado: distribuição próxima à das provas | distância baixa | Distância de variação total **0,10** (0 = igual); dispersão de dificuldade 0,95 do banco | Sim |
| Feedback nível 1 completo (porcentagem por alternativa e taxa de acerto nacional) | 265/265 questões | **265/265** (2020 a 2025, ~2,5 GB lidos em fluxo); correlação -0,785 com a dificuldade oficial | Sim |
| Busca: resposta sempre com fonte e trecho | 100% | **43/43** | Sim |
| Busca: recusa sem base | alta | 13 de 15 recusadas (as 2 restantes acharam questões de prova que de fato falam do assunto) | Sim, com ressalva |
| Busca: encontra o que existe | — | 14 de 18 consultas com base | Parcial |
| Dependências de execução sem vulnerabilidade conhecida | 0 | **0** (`pip-audit`, 18/12/2026; só versões fixas, sem hashes) | Sim |
| API local protegida contra outro site e DNS rebinding | recusa | Host e Origem checados, CSP estrita (D28), 10 testes | Sim, para uso local |
| Testes passando, com e sem rede | todos | **474 passam**, incluindo verificações estáticas do repositório (só 2 módulos usam rede, sem telemetria, sem segredos, versões fixas); sessão, provão e API rodam com rede bloqueada | Sim |
| Explicações geradas: aprovação na verificação, por provedor | — | **Não medido** (nenhum provedor executado) | n/d |

**Ablation (um componente por vez), uniforme:** sem a confirmação do Elo (só BKT) o sistema declara domínio em 4 questões com **precisão 0,00**; só Elo (sem BKT) tem precisão 1,00 e revocação 0,43, **melhor que o motor completo** (0,34 com o mesmo limiar de 0,85); isto significa que, neste simulador, o BKT não ajuda a declarar domínio. Não medidos: revisão espaçada (o simulador não modela esquecimento), pré-requisitos (grafo vazio), explicações geradas e busca como componente de aprendizagem. **Teto de revisões:** com o aluno de 35% de acerto, a parcela de revisão cai de 71% para 28% e as questões novas sobem de 40 para 101 em 7 dias, ao custo de 65 revisões vencidas acumuladas ao fim (contra 16).

Prazo: planejado 21/12/2026 · construído em 17/12/2026 (fatias 1 a 6); falta o que depende de você.

## 5. Como foi feito
Método `projeto-mvp` com desvio registrado (fases 1 a 4 consolidadas no plano e no prompt, por causa do prazo). Seis fatias, cada uma com testes primeiro, evidência e mensagem de commit. 21 decisões em `DECISOES.md`, entre elas: D9 (domínio = mínimo entre BKT e Elo), D14 (limiar 0,80), D15 (agenda com teto), D18 (provão sem nota TRI), D19 (geração só na montagem, verificada contra o gabarito). Cada fonte com hash e data de acesso em `FONTES.md`.

## 6. Problemas que ocorreram
| O que aconteceu | Causa | O que fizemos | Efeito |
|---|---|---|---|
| BKT declarava domínio com 0% de precisão após 3 a 4 questões | O seletor mantém ~65% de acerto e o BKT ignora a dificuldade | D9: confirmação pelo Elo | Precisão de 0,88 a 1,00 |
| Questão 180 com outra questão dentro da imagem | Página de coluna única | Detecção de layout por PDF | Corrigido; achado olhando a imagem, não pelos testes |
| Cada ano de PDF quebrava de um jeito | Layout e formatos mudam | Importador mede o layout, acha títulos por linha, escolhe a prova pela cor | 6 anos importam sem ajuste manual |
| Aluno que erra ficava preso em 8 de 30 habilidades | Prioridade só por menor domínio | D13: lacuna ÷ (1 + praticado) | 25 de 30 cobertas |
| Revisões ocupavam ~70% dos passos | Sem limite diário | D15: teto de revisões | ~28% |
| Busca devolvia lixo para perguntas fora do tema | Exigia só metade das palavras | 60% + radical por prefixo | 13/15 recusas |
| Redações comentadas da Cartilha são todas nota 1.000 e trazem nomes de pessoas | Amostra de ceiling, dado pessoal | Não copiei; script de validação exige notas variadas e 10+ redações | Validação de provedor depende de dados que ainda não tenho (P22) |
| Nenhum acesso a navegador ou Docker | Ambiente | Marcado como não verificado (P15, P16) | Pendências suas |

## 7. Lições aprendidas
- **Funcionou:** simular antes de confiar (o simulador achou o defeito do BKT); medir com sondas aleatórias (o AUC dos itens servidos é ~0,5 por construção); recusar em vez de inventar (vídeo sem minutagem não entra).
- **Não funcionou:** testes automáticos não pegam erro visual (imagem da questão 180); a calibração do motor foi feita em condições (60 questões por habilidade) diferentes do uso real (~9).
- **Faria diferente:** ter modelado a habilidade geral do aluno desde o início (feito no fim, D22: antes, com poucas respostas por assunto, o domínio de todas as habilidades ficava entre 0,15 e 0,23); e ter calibrado o motor com o número real de questões por habilidade.

## 8. Próximos passos e recomendações
| Ação | Responsável | Prioridade |
|---|---|---|
| Decidir a opção da demo e, se quiser imagens de questões, enviar o pedido ao Inep (P3, P25; levantamento em `pesquisa-licenca.md`) | Rodrigo | Alta: bloqueia demo pública e repositório com dados |
| Piloto com alunos reais e coleta de acertos | Rodrigo | Alta: é a única forma de validar aprendizagem |
| Conferir a interface num navegador e o Docker (P15, P16) | Rodrigo | Alta |
| Curar vídeos (P14), preencher pré-requisitos (P1), revisar explicações geradas (P17, P18) | Rodrigo | Média |
| Escolher e validar um provedor de redação com redações de nota oficial variada (P21, P22) | Rodrigo | Média |
| Mais anos e outras áreas | Assistente | Média |
| Decidir se pede autorização ao Inep para usar os manuais dos corretores (têm aviso de sigilo, não foram usados) (P24) | Rodrigo | Baixa |
| Decidir nota TRI (P19) | Rodrigo | Média |
| Demo hospedada (P5) e vídeo de demonstração | Rodrigo (gravação) | Média; roteiro pronto |

## 9. Anexos
`projeto/00-gestao/ficha-projeto.md`, `projeto/05-plano/plano.md`, `projeto/07-qualidade/verificacao.md`, `projeto/07-qualidade/avaliacao-motor.md`, `eval/results/comparacao-motor.md`, `eval/results/avaliacao-sistema.md`, `DECISOES.md`, `FONTES.md`, `projeto/00-gestao/pendencias.md`, `projeto/08-relatorios/roteiro-demonstracao.md`, `projeto/08-relatorios/demo-hospedada.md`, `projeto/00-gestao/mudancas.md`.

## 10. Aprovação
Rodrigo, 17/12/2026 · Aceite: [ ] sim [ ] com ressalvas [ ] não
