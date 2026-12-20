# Pendências do projeto

Lista viva. Atualizada em 18/12/2026. **O que fazer amanhã, em ordem: [amanha.md](amanha.md).** Cada item diz quem faz, por que importa e o que acontece se ficar sem fazer.

## Para o Rodrigo fazer

| # | Pendência | Por que importa | Se não for feito |
|---|---|---|---|
| P1 | **Adiada por decisão sua (D14):** as habilidades começam todas liberadas. Na sua execução manual, preencher à mão `config/prerequisitos_mt.yaml` (30 habilidades; seu nome em `revisado_por`) e rodar `python scripts/load_prereqs.py` | Regra do projeto: o grafo é definido e revisado por você, nunca gerado por IA. É o que impede a dificuldade de subir sem a base | O motor roda com tudo liberado; o ablation de "pré-requisitos" fica sem sentido e a agenda não respeita ordem de conteúdo |
| P2 | ~~Conferir o rodapé de licença~~ **Feito por mim (17/12/2026), no HTML das páginas:** é CC BY-ND 3.0. Os PDFs de prova não trazem aviso nenhum. Se quiser, confira você mesmo no rodapé de uma página do Inep | A frase veio de leitura automatizada, não conferida por pessoa | A decisão D4 (repositório só com metadados) segue como está |
| P3 | **Pesquisa de licença: feita** (`projeto/08-relatorios/pesquisa-licenca.md`). Falta você **decidir**: enviar o pedido ao Inep (rascunho pronto) e escolher a opção da demo (A confirmar, B sem imagens, C, D) | Define se a demo pública pode mostrar imagens de questões e o que vai para o GitHub | Demo e repositório ficam restritos ao mínimo seguro |
| P4 | Escolher a **licença do código** (MIT, Apache-2.0, GPL etc.) | Necessária no README e no repositório público | Repositório sai sem licença |
| P5 | Escolher onde **hospedar a demo**. Busca de 17/12/2026 (blogs, **confira nas páginas oficiais**): Render tem plano gratuito para Docker (512 MB, dorme após 15 min parado); Hugging Face Spaces parece exigir plano pago para Docker; Railway e Fly.io têm créditos pequenos ou só teste; uma VM Always Free da Oracle roda sempre. A demo precisa de banco e imagens, então depende de P3 | Demo hospedada é uma das quatro entregas | Fica só repositório e vídeo |
| P6 | Dizer quais **provedores de API** suportar primeiro (DeepSeek, OpenAI, Anthropic, Ollama) | Fatia 5: interface de provedores e geração na montagem | Implemento só a interface e um provedor local de teste |
| P7 | Informar a **VRAM** da placa (6 ou 8 GB) | O app só oferece modelo local se couber | Modelo local fica desligado por padrão |
| P8 | **Revisar por amostragem** as explicações geradas e escrever os comentários autorais das questões mais erradas (níveis 3 e 4 do feedback) | Só o seu "revisada = verdadeiro" libera o texto gerado como confiável | Explicações geradas continuam rotuladas "não revisada" |
| P9 | Informar a **hora de entrega** na segunda (21/12) | Define se a manhã de segunda conta como tempo de trabalho | Planejo só até domingo à noite |
| P14 | **Curar os vídeos**: assistir ao trecho, anotar minuto inicial e final, conferir a licença e preencher `config/videos_mt.yaml` (seu nome em `revisado_por`), depois `python scripts/load_videos.py`. Candidato já anotado no arquivo | Regra do projeto: vídeo só com link, minutagem e licença verificados; eu não consigo assistir nem ler a licença | A explicação segue só com o texto da Matriz, sem vídeo |
| P15 | **Abrir a interface no navegador** (`python scripts/serve.py --demo`), clicar o fluxo todo e olhar o layout em celular e desktop. Eu não consegui fazer a conferência visual (sem navegador disponível aqui); se quiser, autorize instalar o Playwright na pasta do projeto e eu faço | Testes automáticos cobrem a API, não a aparência nem o uso real | Defeitos visuais ficam para a demo |
| P16 | **Testar o Docker**: abrir o Docker Desktop, rodar `docker compose up --build` na raiz e abrir http://127.0.0.1:8000 (precisa do banco montado em `./data`). Depois `docker compose down` | O serviço do Docker estava desligado aqui; o Dockerfile nunca foi construído | Entrega "docker compose up sobe a demo" fica sem prova |
| P17 | **Escolher o modelo e o provedor de geração** em `config/provedores.yaml` (campo `modelo`, hoje vazio), exportar a chave e rodar `scripts/generate_explanations.py` (ver README). Isto envia texto de questões do Inep a uma API: só com `--confirmo-envio`, e só se aceitar o risco de licença (P2/P3). Com Ollama local nada sai da máquina | As explicações do nível 4 só existem depois disso; hoje o banco não tem nenhuma | O feedback fica nos níveis 1 e 2 |
| P18 | **Revisar as explicações geradas** (P8 detalhado): ler uma amostra, e para as boas marcar `UPDATE explanations SET revisada=1 WHERE id IN (...)` e o mesmo em `alt_explanations` | A verificação automática só garante concordância com o gabarito, não que o raciocínio esteja certo | Rótulo continua "não revisada" |
| P19 | **Decidir sobre a nota TRI**: hoje o relatório mostra % de acertos e diz que a nota TRI não é reproduzível. Se quiser uma estimativa, é preciso confirmar a escala dos parâmetros do Inep (A1 e leitura do dicionário de dados) | Evita exibir um número que pareça nota oficial e não seja | Fica só a %, com a ressalva |
| P20 | **Validar as premissas da prontidão do provão** (70% de cobertura, 3 tentativas, janelas de 20 respostas, 10 pontos) em `limiares.yaml` | Quando o app sugere o provão | Sugere cedo ou tarde demais |
| P21 | **Escolher e validar o provedor de redação**: definir `TUTOR_ESSAY_PROVIDER`, e montar um arquivo `data/redacao_validacao.yaml` com **10 ou mais** redações de nota oficial **variada** (a Cartilha só tem notas 1.000), depois rodar `scripts/validate_essay_provider.py` (formato no cabeçalho do script). Envia os textos a uma API | Sem validação o app não mostra nota de redação, só feedback | Redação por IA fica sem nota |
| P22 | **Achar redações com nota oficial por competência e abaixo de 1.000** (outras cartilhas do Inep, por exemplo as de edições anteriores) e checar a licença delas | Conjunto de validação sem notas baixas não detecta avaliador generoso | Validação do provedor não é possível |
| P23 | **Conferir a estimativa de linhas** (75 caracteres por linha): escreva um texto à mão numa folha de redação e compare com a estimativa do app; ajuste `caracteres_por_linha` | É chute meu | Alertas de "até 7 linhas" imprecisos |
| P24 | **Decidir sobre os manuais dos corretores do Inep** (Competências 1 a 5 e Situações de nota zero): trazem aviso de sigilo da FGV e por isso **não foram usados** (D24). Se quiser usá-los como base da IA, é preciso autorização escrita do Inep/FGV; sem ela, a IA fica só com a Cartilha. Pode apagar os PDFs de `data/raw/redacao/` | Evita copiar, mostrar ou enviar a terceiros um material confidencial | A redação segue só com a Cartilha (já entregue) |
| P25 | **Revisar e enviar (ou não) o pedido ao Inep** em `projeto/08-relatorios/pedido-autorizacao-inep.md` (rascunho; não enviei nada; você confere o canal oficial) | A resposta define se a demo e o vídeo podem mostrar questões | A demo fica na opção B (sem imagens) ou não sai |
| P12 | **Seus próprios testes manuais** de tudo o que já foi entregue. Roteiro abaixo | Os testes automáticos só cobrem o que eu previ; a sua conferência pega o resto (a questão 180 foi um exemplo: só apareceu olhando a imagem) | Erros que passaram despercebidos seguem no projeto até a demo |
| P13 | **Revisar as premissas da agenda** em `config/limiares.yaml` (20 questões/dia, 3 min/questão, 5 min por explicação, revisão 30% com teto de 60%, máximo de 5 por habilidade/dia) e dizer se refletem como você estudaria | São chutes razoáveis, não medidos; mudar é editar uma linha | A agenda funciona, mas pode soar irreal para quem avalia |
| P26 | ~~Revisar os 42 vídeos do site de aulas~~ **Feito pelo Rodrigo em 18/12/2026** (todos aprovados, `revisada: true`). Sobram: anotar a `duracao_min` de cada um em `config/site_conteudo.yaml` (opcional) e a conferência da ligação assunto > habilidade | A revisão por um professor continua não feita | O site diz que a revisão foi do autor, não de um professor |
| P27 | **Decidir a integração das questões como texto no app/site** (D30): mostrar o texto quando a questão não tem alarme (85%) e a imagem nas demais. É uma mudança na tela Estudar do app; o texto das provas fica só no banco local. Confira antes `data/proto/amostra.html` e `data/proto/todas.html` | Define se vale mexer na tela principal | Fica o protótipo; a tela segue com imagem |
| P28 | **OCR de fórmulas (opcional)** para transformar as equações e tabelas que hoje ficam como imagem em texto copiável e buscável. Exige instalar um modelo (pix2tex ou Texify, centenas de MB) ou usar uma API (envia imagens de questões a terceiros, D19) | Química e física dependem disso, quando forem importadas | Fórmulas seguem como imagem fiel |
| P29 | **Criar as credenciais do Google e ligar o login** (D32): passos em `site/README.md` (seção "Login com Google"). Só você pode fazer: exige a sua conta do Google. A chave vai em `site/app/config.local.php`, nunca no chat | Sem isso o botão "Entrar com Google" não aparece | O site segue no modo local, sem login |
| P30 | **Lembretes por e-mail (opcional):** configurar o SMTP (`smtp_*`) e agendar `database/enviar-lembretes.php` uma vez por dia | Sem SMTP os lembretes viram arquivos em `database/outbox/` | Ninguém recebe e-mail |
| P31 | **Revisar os 30 vídeos novos e ler os textos de apoio** (D35): assistir (a lista está em `site/testes/revisao-videos.md`), marcar `revisada: true` + `revisado_por` em `config/site_conteudo.yaml`, ou pedir a troca; idealmente um professor lê Matemática, Natureza e Redação | Os vídeos novos só foram conferidos no oEmbed, e os textos foram escritos por IA | O site já diz que são "ainda não revisados" e "não revisados por um professor" |
| P32 | **IA (D37): conferir a qualidade das respostas.** Fazer 15 a 20 perguntas no chat (e erros no app) e ler as respostas; um professor deveria olhar Matemática, Natureza e Redação. Marcar "Ajudou/Não ajudou" alimenta o cache | As respostas são geradas por IA e só conferidas contra as fontes e o gabarito | O site já rotula "gerada por IA, não revisada" |
| P33 | **IA (D37): guardar a chave e o segredo.** `DEEPSEEK_API_KEY` só no ambiente; `site\iniciar-ia.cmd` cria o segredo do site. Para "Usar a minha conta": escolher o modelo do OpenRouter em `config/provedores.yaml` e testar com uma conta real | Sem a chave o chat só mostra trechos; a conexão por OpenRouter nunca foi testada de verdade | O chat continua útil em modo "só trechos" |
| P34 | **IA (extras, se der tempo):** modelo local (Ollama com Qwen3 ou Gemma 3, placa de 8 GB), embeddings BGE-M3 e, se houver dados, LoRA por área. Medir contra o DeepSeek com o `eval/eval_ai.py` | O produto já funciona só com API; o local dá o modo sem internet completo | Sem internet o chat devolve trechos das fontes |
| P35 | **Subir o `deploy/` com o Tailscale** (D38): criar a chave de autenticação no painel do Tailscale, preencher `deploy/.env` (`TS_AUTHKEY`, `TUTOR_AI_TOKEN`, `DEEPSEEK_API_KEY`) e rodar `docker compose -f deploy/docker-compose.yml up -d --build`. Se for usar o Google, cadastrar o novo retorno `https://tutor-enem.<rede>.ts.net/google-callback.php`. Decidir onde o servidor fica (Windows ligado, `fornexia-srv` ou VPS) | O contêiner do Tailscale nunca foi testado com chave real | Dá para usar `iniciar-publico.cmd` como antes |
| P36 | **IA (D39): tentar enganar o chat.** Todos os ataques medidos foram escritos por mim; um lote novo passou na camada de entrada em 13 de 15. Peça a 2 ou 3 pessoas (ou ao avaliador) para tentar fazer o chat sair do assunto, revelar as regras ou escrever links, e me mande o que passou: eu transformo em teste e ajusto as regras (`config/ai_regras.yaml`). Rodar `python -m eval.eval_ai_security --real` custa uns US$ 0,05. | Rodrigo | Aberta |
| P37 | **Cronograma (D40): conferir o plano.** Gere um cronograma na página Cronograma (com e sem objetivo), leia 2 ou 3 semanas e veja se o ritmo faz sentido (80 min por assunto, revisão aos 7 e 30 dias, simulado a cada 2 semanas). Idealmente um professor opina. Troque a data do Enem quando o Inep publicar o edital de 2027. | Rodrigo | Aberta |
| P38 | **Conferir as imagens das três áreas novas (D41).** Abra 3 imagens de cada ano em `data/images/` (`<ano>_LC_*.png`, `_CH_`, `_CN_`) e veja se cada uma tem **uma questão só e completa**, sem texto cortado nas bordas. Corrigi dois defeitos de recorte, mas não conferi as 1.041 uma a uma. Reinicie o app de questões para ele enxergar o banco novo. | Rodrigo | Aberta |
| P39 | **Chat (D45): testar com perguntas de verdade.** Faça 15 a 20 perguntas do seu jeito em 3 assuntos (uma delas fora do estudo e uma misturando estudo e desvio) e veja: respondeu o que era do assunto? as respostas "sem fonte direta" estão corretas? alguma coisa fora do estudo foi respondida? Anote o que errar em `config/ai_perguntas_novas.yaml`. |
| P40 | **Embeddings (D45).** Baixe o `bge-m3` (`ollama pull bge-m3`, cerca de 1,2 GB, com o Ollama no ar), troque `embeddings.modelo` em `config/ai.yaml`, reconstrua o índice e rode `python -m eval.eval_ai_escopo --rotulo denso` para decidir se `escopo.denso_minimo` deve ser ligado. Não foi medido. |
| P41 | **Prática por assunto (D46): conferir o mapa assunto → habilidades.** Linguagens, Natureza e Humanas foram ligadas às habilidades da Matriz por mim (`config/pratica_assuntos.yaml`). Faça 5 questões de 3 assuntos fora de Matemática e veja se as questões têm a ver com o assunto; peça a um professor que confira o arquivo. Depois de editar: `python scripts/export_pratica_assuntos.py`. |
| P42 | **Licença das imagens de questões no site (D47).** O site (e o pacote da hospedagem) agora publica as imagens das provas do Inep. Decida: enviar o pedido ao Inep (`projeto/08-relatorios/pedido-autorizacao-inep.md`) ou aceitar o risco para a apresentação. Para tirar as imagens: apague `site/public/assets/questoes/` (as questões ficam sem imagem, só com o link da prova). Veja P3. |
| P10 | Commit e push de cada fatia (mensagens entregues por mim) | Combinado: só você sobe o código | |

## Para o assistente fazer (em aberto)


| # | Pendência | Quando |
|---|---|---|
| A1 | ~~Taxa de acerto por item e distribuição das alternativas~~ **Feito: 2020 a 2025, 265 questões (D25)** | Concluída em 17/12/2026 |
| A2 | Ler o Edital 2023 (durações e regras do dia de prova) | Fatia 5 (provão) |
| A3 | Verificar link e licença das fontes didáticas candidatas (MEC RED, PNLD, TV Escola, Univesp). **Parcial (17/12):** busca na web não achou licença publicada para os vídeos da UNIVESP nem da TV Escola; MEC RED/PNLD não verificados | Fatia 4 (explicações com fonte e vídeos) |
| A4 | Licença das redações comentadas da cartilha | Fatia 5 (redação com IA) |
| A5 | ~~Importar mais anos~~ **Feito: 2020 a 2025.** Anos anteriores (2017 a 2019) usam outro padrão de nome de arquivo; ver se vale a pena | Concluída em 17/12/2026 |
| A6 | Demais áreas de conhecimento | Só se sobrar tempo |

## Concluídas
- [x] P11: limiar de domínio **0,80** adotado (17/12/2026), ver D14
- [x] Aprovação da Fase 0 e do plano (17/12/2026)
- [x] Área inicial: Matemática (17/12/2026)
- [x] Prazo: segunda, 21/12/2026

## Roteiro de conferência manual (P12)
Rode com o Python do projeto (`.venv\Scripts\python`), na raiz.
1. **Testes:** `python -m pytest -q` (esperado: todos passam; hoje 171).
2. **Imagens das questões:** abra uma amostra de `data/images/` de cada ano (2020 a 2025) e confira se cada imagem tem uma questão só, completa (enunciado, figuras e as cinco alternativas). Cuidado especial com questões que atravessam coluna/página e com páginas de figura larga.
3. **Mapeamento habilidade:** em 5 questões a sua escolha, compare a habilidade gravada no banco com a que você enxergaria (ela vem do Inep, mas confira se o texto da habilidade faz sentido).
4. **Alternativas sem texto (2020 e 2021):** o texto vem vazio; a imagem é a referência. Confirme que isso não atrapalha o uso.
5. **Sessão:** `python scripts/plan.py --so-mostrar` mostra o plano da semana. Veja se a divisão (revisão x prática, habilidades por dia) parece sensata.
6. **Limiar 0,80:** na sua cabeça, é aceitável dizer que o aluno "domina" uma habilidade com 80%? (Já decidido, mas vale ver na prática.)
7. **Licença (P2/P3):** a confirmação do rodapé do Inep continua sendo sua.
8. Anote o que parecer estranho e me passe.

## Roteiro para me testar: Fatia 5 (provão, busca, geração, Docker)
Suba com `python scripts/serve.py --demo` (use o `.venv`). Marque o que passar e me conte o que estranhar.
1. **Provão, mini-diagnóstico:** aba Provão → "Mini-diagnóstico". Confira: 12 questões, cronômetro de 40 min, grade de números. Marque algumas, **recarregue a página (F5)**: as marcações e o tempo devem continuar. Clique numa alternativa já marcada para desmarcar. Encerre: o relatório mostra a % de acertos, as em branco, as habilidades mais fracas e "domínio antes → depois".
2. **Em branco não é erro:** depois de encerrar com algumas questões em branco, veja na aba Estudar se só as **erradas** voltaram como revisão (as em branco, não).
3. **Provão montado:** 45 questões, 150 min. Faça um segundo montado logo depois: não pode repetir questão do primeiro (se repetir, a tela avisa).
4. **Prova oficial:** escolha 2024: 45 questões, na ordem. Confira 3 questões contra o PDF oficial.
5. **Tempo esgotado:** edite `dia_minutos` em `config/limiares.yaml` para algo pequeno (por exemplo 3), reinicie, comece um provão e espere o relógio chegar a zero: deve encerrar sozinho e abrir o relatório. Volte o valor para 300.
6. **Sugestão de provão:** na aba Provão, o texto "Você está pronto…" ou "Ainda não…" faz sentido com o que você já estudou?
7. **Busca:** aba Buscar. Deve achar: "porcentagem", "números racionais", "probabilidade" (com trecho e fonte). Deve **recusar**: "quem descobriu o Brasil", "capital da França". Tente também uma frase sua e veja se o resultado é razoável (a busca é por palavras, não entende sentido).
8. **Offline:** com o servidor rodando, desligue o Wi-Fi/cabo e use Estudar, Plano, Provão e Buscar. Tudo deve funcionar; vídeos (se houver) ficam ocultos com aviso.
9. **Gerar explicações (P17, se tiver chave ou Ollama):** rode o script com `--limit 5` e leia o que foi gravado e o que foi rejeitado (o script lista os motivos). Depois responda errado uma questão que ganhou explicação e veja o bloco "Por que a X está certa/errada" com o rótulo "gerada por IA… ainda não revisada".
10. **Celular:** abra a página pelo IP da máquina na mesma rede (com `--host 0.0.0.0`, por sua conta e risco na rede local) ou reduza a janela do navegador a ~360 px: dá para responder e usar o provão?
11. **Docker (P16).**
12. **Confira o que eu NÃO fiz:** classificador de tags e roteador (cortados, D20), redação, ablation por componente, nota TRI (P19).

## Roteiro para me testar: habilidade compartilhada e redação
Com `python scripts/serve.py --demo` (ou sem `--demo` para a redação salvar).
1. **Redação, camada 1:** aba Redação. Cole um texto próprio de 3 linhas e clique em "Analisar linhas e cópia": deve avisar "Risco de nota zero ... até 7 linhas". Cole um texto longo seu: sem alerta.
2. **Cópia:** abra "Textos motivadores", cole um parágrafo qualquer de notícia e copie 2 frases dele no seu texto. Deve listar os trechos copiados e dizer que essas linhas não contam. Troque algumas palavras no meio: a cópia some (limite de 6 palavras seguidas; é uma premissa, P23).
3. **Autoavaliação:** marque os níveis das 5 competências lendo os textos oficiais (são os da Cartilha do Inep): a soma aparece. Tente enviar sem marcar tudo: pede as cinco.
4. **IA desligada:** sem variáveis de ambiente, o bloco de IA deve dizer que não há provedor. No `--demo`, deve dizer que está desligada.
5. **IA ligada (P21, se tiver chave ou Ollama):** com um provedor ligado e **não validado**, deve mostrar o feedback por competência e a frase "só feedback, sem nota". Com API, a caixa de consentimento deve ser obrigatória (sem marcar, recusa). Confira se os "possíveis desvios" citados existem mesmo no seu texto e se o aviso "não é a nota do Inep" aparece.
6. **Validação (P21/P22):** rode o script com um conjunto de 3 redações: deve recusar (mínimo de 10).
7. **Habilidade compartilhada:** na aba Domínio, depois de responder ~20 questões, as habilidades que você ainda não treinou devem estar por volta de 15% a 25% e as que você acertou, mais altas. Compare no Plano: habilidades em que você errou ganham mais questões.
8. **Banco antigo:** se você já tinha progresso salvo (sem `student_global`), abra o app: o domínio que você tinha não deve mudar de repente (migração).
9. **Leia o que mediu:** `eval/results/multi-habilidade.md` (ganho modesto, com os números) e confirme se aceita o peso 0,25.

## Roteiro para me testar: redação reforçada
Com `python scripts/serve.py` (aba Redação).
1. **Pontos de atenção:** em cada competência da autoavaliação, abra "Pontos de atenção (Cartilha do Participante)": os textos devem ser explicações do Inep sobre a competência, com a página do PDF. Leia se ajudam um aluno de verdade ou se há trecho confuso ou específico demais de uma prova (a Cartilha comenta a proposta de 2021).
2. **Nota zero:** marque uma das 12 situações e calcule: deve aparecer o aviso de que a banca zeraria a redação, **sem** apagar a soma dos níveis. Confira o texto das 12 com a p. 8 da Cartilha.
3. **Tangenciamento:** marque o campo e dê 160 em todas as competências: C2, C3 e C5 devem cair para 40, com a explicação.
4. **IA (P21, se tiver provedor):** nas respostas, procure o bloco "Possível situação de nota zero": só devem aparecer as situações 1, 2, 7, 8, 9 ou 10, com o aviso de que só a banca decide. Escreva de propósito um texto narrativo (sem argumentação) e veja se a IA aponta a situação 2 e se aplica o teto do tangenciamento quando disser que há.
5. **Decisão P24:** diga se quer pedir autorização ao Inep para usar os manuais dos corretores. Sem isso, nada deles entra no projeto. Se quiser, apague `data/raw/redacao/Competencia_*.pdf` e `Situacoes_nota_zero.pdf`.

## Roteiro para me testar: dados nacionais (A1)
1. Responda uma questão (aba Estudar): o feedback deve mostrar "Quem fez esta prova no Enem marcou: A: x% ..." e "acerto nacional: y%". Confira em 2 ou 3 questões se os percentuais somam 100% e se o acerto nacional bate com o percentual da alternativa certa.
2. Faça um provão oficial (aba Provão) e abra o relatório: deve mostrar "Taxa de acerto nacional nestas questões: z%" (≈ 29% a 33% para a Matemática).
3. Estranhou algum número? O dado vem do arquivo de resultados do Inep (FONTES.md, "A1"); se um percentual parecer absurdo numa questão específica, me diga qual.

## Roteiro para me testar: licença
1. Abra o rodapé de qualquer página do Inep sobre o Enem e veja se a frase da CC BY-ND 3.0 está lá (eu a li no HTML das 4 páginas).
2. Leia a seção 5 de `pesquisa-licenca.md` e escolha a opção da demo (A, B, C ou D). Se escolher B, me diga e eu construo o modo "sem imagens de questões".
3. Releia o rascunho do pedido ao Inep e ajuste os dados pessoais antes de enviar; se tiver advogado de confiança, mostre a ele a seção 3 da pesquisa.

## Roteiro para me testar: demo sem imagens (opção B)
1. `python scripts/build_demo_db.py` e depois `DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py`.
2. Estudar: cada questão deve aparecer como "Enem ANO, questão N" com o link para a prova no site do Inep (confira se o link abre o PDF certo) e, abaixo, os botões A a E. Responda: o feedback deve mostrar gabarito, habilidade, fonte e a porcentagem por alternativa, **sem imagem nem explicação gerada**.
3. Buscar: "porcentagem" não deve devolver trechos de questões (só habilidades). Provão: as questões aparecem com o link, sem imagem.
4. Abra `data/db/demo.db` num visualizador SQLite (por exemplo, DB Browser) e confirme que `items.enunciado` está vazio.
5. Pergunte-se: essa experiência serve para quem for te avaliar? Se não, a saída é a opção A (pedido ao Inep).
