# Tutor adaptativo para o Enem (MVP)

Tutor individual para o Enem, com questões oficiais de **Linguagens, Ciências Humanas, Ciências da Natureza e Matemática** (2020 a 2025). Acompanha o aluno por habilidade da Matriz de Referência, aumenta a dificuldade de forma gradual, organiza uma agenda de 7 dias, aplica provões e só mostra conteúdo com **fonte citada**. Funciona **offline**, sem GPU e sem IA generativa. Recursos de IA e internet são opcionais e ficam desligados por padrão.

> **Estado (Fatia 6 de 6, com pendências suas):** motor, sessão, agenda, provão, busca, interface web, modo demonstração, interface de provedores e geração na montagem estão prontos e testados (contagem de testes na tabela abaixo). O relatório final com números está em `projeto/08-relatorios/relatorio-final.md`; faltam a demo hospedada e o vídeo (dependem de licença, hospedagem e gravação). Itens que dependem de pessoa e ainda estão abertos (licença das provas, curadoria de vídeos, pré-requisitos, revisão de textos gerados) estão em `projeto/00-gestao/pendencias.md`. As quatro áreas de questões estão importadas (D41); pré-requisitos e vídeos curados só existem para Matemática. A redação tem as três camadas (com os critérios e as orientações da Cartilha do Inep; os manuais dos corretores têm aviso de sigilo e não são usados), mas a correção por IA nunca foi executada com modelo real.

**Privacidade e segurança:** o app é local e offline; a API só aceita a própria máquina e recusa envios vindos de outros sites, e a página roda sem script em linha (D28). Não há telemetria e nenhum dado sai do seu computador. Provedores de geração só ligam se você mandar (`TUTOR_ENABLE_PROVIDERS=1`), a chave fica só em variável de ambiente e texto do aluno nunca vai a uma API sem o seu consentimento. Há testes que comprovam que a sessão, o provão e a interface funcionam sem acesso à rede.

## O que tem

| Recurso | Como funciona |
|---|---|
| Motor adaptativo | Elo (dificuldade do item × habilidade do aluno) + BKT (domínio da habilidade) + revisão espaçada SM-2. Domínio efetivo = mínimo entre BKT e Elo (D9); o rating do aluno é geral + desvio por habilidade (D22). Limiares em `config/limiares.yaml` |
| Sessão de estudo | Revisão vencida, explicação com a fonte da Matriz, prática por lacuna; feedback com gabarito, habilidade, fonte, porcentagem de participantes por alternativa e acerto nacional (microdados do Inep) e explicação gerada rotulada |
| Caderno de erros | Todo erro volta em intervalos crescentes, com teto diário para não engolir o conteúdo novo |
| Agenda | Plano de 7 dias recalculado a cada dia; habilidade fraca ganha mais tempo (D15) |
| Provão | Oficial (um ano do Inep), montado (inéditas, distribuição próxima à das provas) e mini-diagnóstico; cronômetro proporcional ao Edital; relatório por habilidade (D18) |
| Busca nas fontes | SQLite FTS5, local; sempre com fonte; recusa quando não há base (D20) |
| Explicações geradas | Geradas na montagem, verificadas contra o gabarito oficial, rotuladas e "não revisadas" até você revisar (D19) |
| Redação | Contagem de linhas e cópia, autoavaliação pelos critérios oficiais da Cartilha, IA opcional com duas leituras e nota só para provedor validado (D23) |
| Vídeos nas questões | Catálogo curado por pessoa, só link e minutagem; hoje vazio (D17) |
| IA: orquestrador e especialistas | `src/tutor/ai/` (D37): roteador de área e assunto (TF-IDF em CPU), um especialista por assunto com RAG (FTS5 + TF-IDF + RRF), respostas salvas por área, recusa sem base e provedor DeepSeek por padrão. Alimenta o **chat de dúvidas** do site e o **feedback de questão errada** do app. Opcional e desligado sem a chave; medido em `eval/results/ia-orquestrador.md`. **Segurança (D39):** guardrails contra injeção de prompt, escopo só de estudo e conferência da saída, regras em `config/ai_regras.yaml`, medidas em `eval/results/ia-seguranca.md` |
| Site de aulas (PHP) | `site/`: 72 videoaulas do YouTube em 36 assuntos, por área > assunto, com texto de apoio, as habilidades da Matriz, progresso, painel que lê o plano e os provões deste app, contas (Google ou e-mail e senha) e modo claro/escuro. 42 vídeos foram assistidos pelo autor e 30 ainda não, e nenhum por um professor (D29, D32, D35, D36). Ver [site/README.md](site/README.md). Tem **calendário** com .ics e link do Google Agenda (D31) |
| Modo demonstração | `DEMO_MODE=1`: perfil de exemplo em memória, nada é gravado (D16) |

## Para quem está avaliando (10 minutos)

| Quero ver... | Onde |
|---|---|
| O resultado, com números e limites ditos com franqueza | [relatório final](projeto/08-relatorios/relatorio-final.md) (resumo na seção 1) |
| Como cada critério foi verificado, e o que **não** foi | [verificação](projeto/07-qualidade/verificacao.md) |
| As decisões e o porquê (38, incluindo as que contrariam o plano original) | [DECISOES.md](DECISOES.md) |
| De onde vem cada dado e o que sei sobre a licença | [FONTES.md](FONTES.md) e a [pesquisa de licença](projeto/08-relatorios/pesquisa-licenca.md) |
| O motor contra uma regra simples, com ablation | [comparação do motor](eval/results/comparacao-motor.md) e [avaliação do sistema](eval/results/avaliacao-sistema.md) |
| O app funcionando | as telas abaixo, ou `python scripts/serve.py --demo` |
| Os testes | `pytest` (735, incluindo sessão, provão, API com a rede bloqueada e o site de aulas) |

## Arquitetura

![Arquitetura: Inep, importadores, SQLite local, motor, sessão, busca, API local e navegador; provedores de IA opcionais](docs/img/arquitetura.svg)

Tudo o que o aluno usa roda no computador dele. A internet só entra na montagem do banco (uma vez) e, se a pessoa ligar de propósito, nos provedores de IA.

## Telas

Capturas do modo demonstração **sem imagens de questões** (a licença das provas ainda está em confirmação com o Inep, ver `projeto/08-relatorios/pesquisa-licenca.md`): cada questão aparece como link para a prova original no site do Inep. Com as provas montadas localmente, a questão aparece como imagem.

| | |
|---|---|
| ![Feedback de uma questão, com as barras de porcentagem por alternativa](docs/img/estudar-feedback.png) **Estudar:** gabarito, habilidade com a fonte citada e o que os participantes do Enem marcaram | ![Agenda de 7 dias](docs/img/plano.png) **Plano:** sete dias, com revisão do caderno de erros e uma linha por habilidade |
| ![Domínio por habilidade](docs/img/dominio.png) **Domínio:** barras coloridas pelo estágio da política | ![Relatório do provão](docs/img/provao-relatorio.png) **Provão:** relatório por habilidade, comparado ao acerto nacional |
| ![Redação](docs/img/redacao.png) **Redação:** linhas, cópia, autoavaliação com os critérios do Inep | ![Celular](docs/img/estudar-celular.png) **Celular:** mesma tela, sem rolagem horizontal |

## Instalação e uso

Requer Python 3.12. Dois passos: instalar e montar o banco (a montagem precisa de internet; o uso, não).

```bash
python -m venv .venv
.venv/Scripts/activate                 # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[web,ingest,dev]"

# montar o banco local (baixa provas e tabelas do Inep; leva alguns minutos)
python scripts/import_matriz.py
for ano in 2020 2021 2022 2023 2024 2025; do python scripts/fetch_inep.py --year $ano --dia1-caderno CD2; done
python scripts/import_exam.py --year todos --area todas      # Linguagens, Humanas, Natureza e Matemática

python scripts/serve.py                # http://127.0.0.1:8000
python scripts/serve.py --demo         # demonstração (ou DEMO_MODE=1)
python scripts/plan.py --so-mostrar    # agenda de 7 dias no terminal
pytest                                 # 735 testes
```

**Docker** (não executei o build nesta máquina: o serviço do Docker estava desligado; veja `projeto/00-gestao/pendencias.md`, P16):

```bash
docker compose up --build              # http://127.0.0.1:8000, lê o banco em ./data
DEMO_MODE=1 docker compose up --build  # demonstração
```
O banco e as imagens ficam em `./data` (fora do Git e fora da imagem). A imagem instala só `requirements-web.lock`, sem scripts de instalação do projeto.

### Demo pública sem imagens de questões

```bash
python scripts/build_demo_db.py                  # data/db/demo.db: sem texto nem imagem de questões
DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py
```
Cada questão aparece como "Enem ANO, questão N" com o link da prova no site do Inep. Existe porque a licença das provas ainda não foi confirmada (`projeto/08-relatorios/pesquisa-licenca.md`).

Todos os métodos da arquitetura (dados, motor, orquestrador, RAG, guardrails, cronograma, site, Tailscale e contêineres) estão em [docs/METODOS.md](docs/METODOS.md) e no anexo da apresentação.

### Levantar tudo de uma vez (D42)
No Windows, `iniciar-tudo.cmd` sobe os contêineres (Tailscale + site + IA, o link `https://tutor-enem.<rede>.ts.net`) e o sistema local (IA, site de aulas e app de questões, ligados entre si); `situacao.cmd` confere, `parar-tudo.cmd` para, `iniciar-automatico.cmd` sobe os contêineres ao entrar no Windows. Detalhes em [deploy/README.md](deploy/README.md).

### Cronograma até o Enem (opcional, D40)
Na página **Cronograma** do site (conta + IA ligada), o aluno escolhe desde quando estuda, o dia do Enem, os dias da semana e o tempo por dia; o sistema distribui os 36 assuntos com revisões, simulados e dois provões completos, e a IA (só com o aceite) ajusta as prioridades a partir do objetivo escrito. As datas são calculadas pelo código (`src/tutor/ai/planner.py`); o plano aparece também no calendário e no `.ics`. A data do Enem de 2027 no formulário é uma **estimativa** (7/11/2027).

### Chat de dúvidas e feedback com IA (opcional, D37)
```bash
# a chave do DeepSeek fica SÓ no ambiente (nunca em arquivo)
set DEEPSEEK_API_KEY=...                       # Windows; em Linux/macOS: export
python scripts/build_ai_index.py               # índice por área (data/ai/), sem chamar API
site\iniciar-ia.cmd                            # sobe o serviço de IA e cria o segredo compartilhado com o site
set TUTOR_ENABLE_AI=1 && python scripts/serve.py   # o app local ganha "Explicar meu erro com IA"
python -m eval.eval_ai                         # mede roteador, recuperação, recusa, cache e custo (sem API)
python -m eval.eval_ai_security                # mede os guardrails e o escopo (sem API; com --real usa o modelo, custa uns US$ 0,05)
```
Sem a chave, o chat responde só com trechos das fontes. O aluno precisa aceitar antes de a pergunta sair do computador. Só responde dúvidas de estudo dos assuntos do site, barra tentativas de injeção de prompt e confere a resposta antes de mostrá-la (D39). Detalhes e custos: [DECISOES.md](DECISOES.md) D37 e D39 e [site/README.md](site/README.md).

### Redação com IA (opcional)

```bash
# escolha o modelo em config/provedores.yaml, exporte a chave e o provedor da redação
export TUTOR_ENABLE_PROVIDERS=1 DEEPSEEK_API_KEY=... TUTOR_ESSAY_PROVIDER=deepseek
python scripts/serve.py
# para a nota aparecer, valide o provedor com redações de nota oficial (ver o cabeçalho do script):
python scripts/validate_essay_provider.py --provider deepseek --dataset data/redacao_validacao.yaml --confirmo-envio
```
Sem validação, a IA mostra só o feedback. O texto só sai do computador com o seu consentimento marcado na tela.

### Geração opcional (explicações do nível 4)

```bash
# 1) escolha o modelo em config/provedores.yaml (vem vazio) e exporte a chave
export TUTOR_ENABLE_PROVIDERS=1 DEEPSEEK_API_KEY=...
python scripts/generate_explanations.py --provider deepseek --limit 20 --confirmo-envio
```
Isto envia o texto de questões do Inep ao provedor (nenhum dado do aluno); com `ollama` local nada sai da máquina. O que o modelo disser que contradiz o gabarito oficial é descartado.

### Porcentagem de erro e explicação do erro no site (quatro áreas)

Depois que o aluno responde uma questão no site, aparecem a barra com a % de participantes do Enem que erraram, a distribuição por alternativa e, quando existe, a explicação do erro. A leitura dos microdados e a geração rodam no seu computador; a hospedagem só guarda e mostra.

```bash
# 1) % de acerto e distribuição (microdados do Inep: cerca de 400 MB por ano, lidos em fluxo do ZIP remoto)
python scripts/fetch_results.py --year 2023 --areas todas        # repita para 2020 a 2025; confere o gabarito e para se não bater
# 2) explicações (envia o texto de questões do Inep ao provedor, só com a sua confirmação)
set TUTOR_ENABLE_PROVIDERS=1 & set DEEPSEEK_API_KEY=...          # Windows; a chave só no ambiente
python scripts/generate_explanations.py --provider deepseek --areas MT,CN,CH,LC --limit 500 --confirmo-envio
# 3) arquivo para o site
python scripts/exportar_feedback_questoes.py                     # gera feedback_questoes.json
# 4) na hospedagem: envie o JSON para database/ e rode
php database/carregar-feedback.php                               # grava na tabela questoes_feedback
```
A explicação só é gravada se concordar com o gabarito oficial e sai com o rótulo "gerada por IA, não revisada". Questões sem texto utilizável (figuras) ficam só com a barra. Uma nova rodada do passo 2 tenta apenas o que ainda falta.

## Estrutura

- `src/tutor/engine/`: Elo, BKT, SM-2, política e tutor adaptativo
- `src/tutor/session.py`, `agenda.py`, `exam.py`, `search.py`: sessão, agenda, provão, busca
- `src/tutor/generation.py`, `providers/`: geração na montagem e interface de provedores
- `src/tutor/essay.py`, `ingest/redacao.py`: redação (linhas, cópia, autoavaliação, IA) e critérios oficiais
- `src/tutor/ingest/`, `knowledge/`: validador de fonte, importadores (Matriz, provas), pré-requisitos e vídeos
- `deploy/`: hospedagem em contêineres Linux com o endereço `https://tutor-enem.<rede>.ts.net` (Tailscale, site, IA); passo a passo em [deploy/README.md](deploy/README.md) (D38)
- `deploy/HOSPEDAGEM-COMPARTILHADA.md`: o site numa hospedagem comum (PHP + SQLite), pacote gerado por `scripts/empacotar_hospedagem.py` (D44)
- `src/tutor/ai/`: orquestrador, roteador, RAG por área, respostas salvas e serviço de IA (D37); `scripts/serve_ai.py`, `scripts/build_ai_index.py`, `eval/eval_ai.py`
- `src/tutor/web/`: API FastAPI e página única sem CDN; `src/tutor/demo.py`: perfil de exemplo
- `site/`: site de aulas em PHP (área > assunto > vídeo, progresso, admin); `config/site_conteudo.yaml` é a fonte do conteúdo e `src/tutor/site_seed.py` + `scripts/export_site_seed.py` o validam e geram `site/database/semente.json`
- `config/`: `limiares.yaml` (todos os limiares), `redacao_criterios.yaml` (texto oficial do Inep), `provedores.yaml`, `prerequisitos_mt.yaml` e `videos_mt.yaml` (a preencher por você)
- `eval/`: simulador de alunos e comparação com a regra por nível (`python -m eval.run_comparison`) e avaliação do sistema no banco real (`python -m eval.eval_system`) e `python -m eval.multiskill` (habilidade compartilhada)
- `scripts/`: baixar e importar dados, servir, planejar, gerar explicações
- `FONTES.md` (fontes, licenças e pendências), `DECISOES.md` (D1 a D41), `projeto/` (plano, diário, avaliação)

## Limitações honestas

- Quatro áreas de questões (D41), mas **pré-requisitos e vídeos curados só existem para Matemática**; a taxa de acerto nacional e a distribuição das alternativas existem para as quatro áreas (microdados do Inep, 2020 a 2025); em Linguagens ficam de fora as 5 questões de língua estrangeira de cada ano. O provão é de **uma área por vez** (45 questões, 150 min, proporcional ao Edital 2023), não um dia inteiro.
- A nota do provão é a porcentagem de acertos; a nota TRI do Inep não é reproduzível e não é estimada.
- A nota de redação por IA só aparece para provedor validado contra redações com nota oficial, e nenhum foi validado.
- A licença das provas do Inep está "A CONFIRMAR": o repositório público não deve conter PDFs, imagens nem o banco.
- As questões **como texto** (D30) são um protótipo local: 85% das 270 saem sem sinal de risco, o resto cai na imagem original; gráficos, tabelas e equações com fração continuam imagem (sem OCR). O texto das provas não vai ao repositório nem à demo pública.
- Os 72 vídeos do site de aulas foram escolhidos por busca. Os **42 primeiros foram assistidos e aprovados pelo autor** e os **30 mais recentes ainda não foram revisados** (aparecem como "sugeridos"). Nenhum passou por um professor, e a duração não foi anotada. Os textos de apoio de cada assunto foram escritos para o projeto e também não foram revisados por um professor. A ligação assunto > habilidade é uma sugestão. Só Matemática tem as habilidades da Matriz importadas.
- Não há aluno real nos testes: a eficácia pedagógica só foi medida em alunos simulados (`projeto/07-qualidade/avaliacao-motor.md`).

## Licença

A licença do código ainda não foi escolhida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
