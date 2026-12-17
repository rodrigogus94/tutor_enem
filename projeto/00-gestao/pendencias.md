# Pendências do projeto

Lista viva. Atualizada em 17/12/2026 (após a Fatia 4, parte 2: agenda). Cada item diz quem faz, por que importa e o que acontece se ficar sem fazer.

## Para o Rodrigo fazer

| # | Pendência | Por que importa | Se não for feito |
|---|---|---|---|
| P1 | **Adiada por decisão sua (D14):** as habilidades começam todas liberadas. Na sua execução manual, preencher à mão `config/prerequisitos_mt.yaml` (30 habilidades; seu nome em `revisado_por`) e rodar `python scripts/load_prereqs.py` | Regra do projeto: o grafo é definido e revisado por você, nunca gerado por IA. É o que impede a dificuldade de subir sem a base | O motor roda com tudo liberado; o ablation de "pré-requisitos" fica sem sentido e a agenda não respeita ordem de conteúdo |
| P2 | Conferir o rodapé de licença em uma página do Inep (frase CC BY-ND 3.0) e a ficha técnica dos PDFs de prova | A frase veio de leitura automatizada, não conferida por pessoa | A decisão D4 (repositório só com metadados) segue como está |
| P3 | Dizer quando fazer a **pesquisa de licença** (você já autorizou a busca na internet) | Define se a demo pública pode mostrar imagens de questões e o que vai para o GitHub | Demo e repositório ficam restritos ao mínimo seguro |
| P4 | Escolher a **licença do código** (MIT, Apache-2.0, GPL etc.) | Necessária no README e no repositório público | Repositório sai sem licença |
| P5 | Escolher onde **hospedar a demo** (vou listar planos gratuitos atuais antes, na Fatia 5) | Demo hospedada é uma das quatro entregas | Fica só repositório e vídeo |
| P6 | Dizer quais **provedores de API** suportar primeiro (DeepSeek, OpenAI, Anthropic, Ollama) | Fatia 5: interface de provedores e geração na montagem | Implemento só a interface e um provedor local de teste |
| P7 | Informar a **VRAM** da placa (6 ou 8 GB) | O app só oferece modelo local se couber | Modelo local fica desligado por padrão |
| P8 | **Revisar por amostragem** as explicações geradas e escrever os comentários autorais das questões mais erradas (níveis 3 e 4 do feedback) | Só o seu "revisada = verdadeiro" libera o texto gerado como confiável | Explicações geradas continuam rotuladas "não revisada" |
| P9 | Informar a **hora de entrega** na segunda (21/12) | Define se a manhã de segunda conta como tempo de trabalho | Planejo só até domingo à noite |
| P12 | **Seus próprios testes manuais** de tudo o que já foi entregue. Roteiro abaixo | Os testes automáticos só cobrem o que eu previ; a sua conferência pega o resto (a questão 180 foi um exemplo: só apareceu olhando a imagem) | Erros que passaram despercebidos seguem no projeto até a demo |
| P13 | **Revisar as premissas da agenda** em `config/limiares.yaml` (20 questões/dia, 3 min/questão, 5 min por explicação, revisão 30% com teto de 60%, máximo de 5 por habilidade/dia) e dizer se refletem como você estudaria | São chutes razoáveis, não medidos; mudar é editar uma linha | A agenda funciona, mas pode soar irreal para quem avalia |
| P10 | Commit e push de cada fatia (mensagens entregues por mim) | Combinado: só você sobe o código | |

## Para o assistente fazer (em aberto)

| # | Pendência | Quando |
|---|---|---|
| A1 | Taxa de acerto por item e distribuição das alternativas (arquivo de resultados de 1,7 GB, leitura em fluxo) | Depois do motor; Elo inicial usa o parâmetro `b` do Inep até lá |
| A2 | Ler o Edital 2023 (durações e regras do dia de prova) | Fatia 5 (provão) |
| A3 | Verificar link e licença das fontes didáticas candidatas (MEC RED, PNLD, TV Escola, Univesp) | Fatia 4 (explicações com fonte e vídeos) |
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
