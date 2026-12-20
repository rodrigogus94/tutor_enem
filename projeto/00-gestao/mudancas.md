# Mudanças de escopo e de plano

Registro do que mudou em relação ao prompt inicial e ao plano 0.1. Cada linha diz o motivo e quem decidiu.

| Data | Mudança | Motivo | Decidido por |
|---|---|---|---|
| 17/12/2026 | Prazo de 4 semanas do prompt vira segunda, 21/12/2026 | Prazo real informado | Rodrigo |
| 17/12/2026 | Fases 1 a 4 do método consolidadas no plano e no prompt inicial | Prazo curto; o prompt já tinha problema, requisitos e desenho | Rodrigo (aprovou o plano) |
| 17/12/2026 | Só a área de Matemática | Escolha da área inicial; tempo | Rodrigo |
| 17/12/2026 | Commits e pushes feitos só por Rodrigo; assistente entrega as mensagens | Preferência | Rodrigo |
| 17/12/2026 | Limiar de domínio de 0,85 (prompt) para 0,80 | Simulador: revocação 0,33 para 0,62 com precisão ~0,90 | Rodrigo (D14) |
| 17/12/2026 | Pré-requisitos entre habilidades: todas liberadas por ora | Análise do grafo ficou para a execução manual dele | Rodrigo (D14) |
| 17/12/2026 | Domínio efetivo = mínimo entre BKT e Elo (não só BKT) | BKT sozinho declarava domínio falso | Assistente, medido (D9) |
| 17/12/2026 | Teto diário de revisões na agenda | Revisões ocupavam ~70% das sessões | Assistente, medido (D15) |
| 17/12/2026 | Sem estimativa de nota TRI no provão | Escala dos parâmetros do Inep não confirmada | Assistente (D18); decisão aberta em P19 |
| 17/12/2026 | Interface em HTML/JavaScript puro, sem HTMX | Offline e sem CDN | Assistente (D16) |
| 17/12/2026 | Catálogo de vídeos entregue vazio | Sem minutagem nem licença verificáveis; recusei inventar | Assistente (D17) |
| 17/12/2026 | Classificador de tags e roteador de especialistas cortados | Uma área só; sem dado de treino confiável | Assistente (D20) |
| 17/12/2026 | Habilidade compartilhada adicionada ao motor | Poucas questões por habilidade no banco real | Rodrigo pediu; peso medido (D22) |
| 17/12/2026 | Redação entrou (3 camadas), com IA sem nota até validar o provedor | Rodrigo pediu | Rodrigo (D23) |
| 17/12/2026 | Demo hospedada e vídeo ficam fora do que o assistente entrega | Dependem de licença (P3), hospedagem (P5) e gravação | Aguardando Rodrigo |
| 17/12/2026 | Manuais dos corretores (Competências 1 a 5 e Situações de nota zero) **não usados**, ao contrário do prompt | Aviso de sigilo da FGV na p. 2 de cada um; redação reforçada só com a Cartilha | Assistente (D24); decisão aberta em P24 |
| 17/12/2026 | Pesquisa de licença das provas concluída; regra de D26: sem imagens de questões em demo/vídeo públicos até confirmação do Inep | Frase CC BY-ND 3.0 confirmada no HTML; PDFs sem aviso; dúvidas jurídicas em aberto | Assistente (D26); decisão do Rodrigo em P3 e P25 |
| 18/12/2026 | Playwright instalado só como ferramenta de desenvolvimento (`tools/visual/`, versão fixa) | Rodrigo autorizou, para eu ver as telas e melhorar o visual | Rodrigo |
| 18/12/2026 | Endurecimento da API local (Host, Origem, CSP) e página dividida em HTML, CSS e JS | Revisão de segurança própria | Assistente (D28); atenção: a hospedagem exige `TUTOR_ALLOWED_HOSTS` || 18/12/2026 | Site de aulas em PHP incorporado (`site/`), com modelo área > assunto > vídeo, progresso real e painel ligado ao app | Rodrigo pediu para aproveitar o layout do `tutor-enem-demo` e associar cada vídeo ao seu assunto | Rodrigo (D29) |
| 18/12/2026 | 42 vídeos entram como "sugeridos, ainda não revisados" (sem duração, sem licença de reuso conhecida) | Só consegui confirmar que existem e permitem incorporar; não consigo assistir | Assistente (D29); revisão em P26 |
| 19/12/2026 | 15 assuntos e 30 vídeos novos, mais texto de apoio em todos os 36 assuntos; os 30 vídeos entram como "sugeridos, ainda não revisados" | Pedido do Rodrigo: mais detalhe e mais conteúdo em todas as áreas | Rodrigo; assistente (D35); revisão em P31 |
| 19/12/2026 | Reaberta a D20: orquestrador, roteador de área e assunto, especialistas por assunto com RAG, chat de dúvidas no site, feedback de erro por IA e respostas salvas por área. A regra de "nada gerado em tempo real" ficou suspensa para o chat e o feedback, com cache, rótulo e fonte | Pedido do Rodrigo, que será avaliado por orquestração e IA | Rodrigo; assistente (D37); qualidade em P32 |
| 19/12/2026 | Segurança da IA (D39): guardrails contra injeção de prompt, escopo só de estudo, conferência da saída, prompt p3 (as respostas salvas do p2 deixam de valer) | Pedido do Rodrigo, que será avaliado em tecnologia de IA | Regras em `config/ai_regras.yaml`; medidas em `eval/results/ia-seguranca.md` |
| 19/12/2026 | Cronograma de estudo até o Enem (D40): datas calculadas pelo código, prioridades ajustadas pela IA, simulados e dois provões; nome do provedor de IA sai da mensagem do chat | Pedido do Rodrigo | Data do Enem 2027 é estimativa (7/11/2027); nome do provedor mantido só na política de privacidade |
| 19/12/2026 | O escopo "só Matemática" do app de questões acaba: entram Linguagens, Humanas e Natureza (2020 a 2025); app de questões passa ao visual do site; menu do site ganha Página inicial (D41) | Pedido do Rodrigo | Língua estrangeira (5 questões por ano) fora; taxa de acerto nacional, pré-requisitos e vídeos só de Matemática |
| 19/12/2026 | Um comando para levantar contêineres e sistema local (`tutor.ps1`); home mostra quem entrou (D42) | Pedido do Rodrigo | O link só existe com o computador ligado e o Docker aberto |
| 19/12/2026 | Limite diário de IA por pessoa: 30 chamadas pagas por 24 h (D43) | Proteger a chave do dono depois da pergunta sobre quem de fora a usa | Quem criar várias contas multiplica o limite; o teto global de US$ 2 segue como trava |
