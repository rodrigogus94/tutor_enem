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
