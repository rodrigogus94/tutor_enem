# Tutor adaptativo para o Enem

Tutor individual para o Enem, com **1.041 questões oficiais** de Linguagens, Ciências Humanas, Ciências da Natureza e Matemática (2020 a 2025), **72 videoaulas** em 36 assuntos e um motor adaptativo que acompanha o aluno por habilidade da Matriz de Referência. Só mostra conteúdo com **fonte citada**. Recursos de IA e de internet são opcionais, dependem do aceite da pessoa e ficam desligados por padrão.

**Site no ar:** <https://tutor-enem.com> (hospedagem compartilhada, PHP + SQLite).

O projeto tem duas partes que se complementam:

| Parte | O que faz | Onde roda |
|---|---|---|
| **Site de aulas e questões** (`site/`, PHP + SQLite) | Aulas por área e assunto, contas (e-mail e senha ou Google), painel, calendário, cronograma até o Enem, chat de dúvidas com IA e **prática de questões** com gabarito, **barra de % de erro** e explicação do erro | Na Hostinger (`tutor-enem.com`) ou no seu computador |
| **App de questões adaptativo** (`src/`, Python + SQLite) | Elo + BKT + revisão espaçada, caderno de erros, agenda de 7 dias, provão, redação, busca nas fontes | Só no computador do autor, offline, para uma pessoa |

> **Estado em 20/12/2026.** Prontos e testados (735 testes na última execução registrada, D47; não os rodei de novo ao escrever este texto): as quatro áreas de questões, o motor, a sessão, a agenda, o provão, a busca, o site de aulas e questões no ar, a IA de dúvidas e a geração de explicações. O relatório [`projeto/08-relatorios/relatorio-final.md`](projeto/08-relatorios/relatorio-final.md) é um **retrato de 17/12** (ainda só Matemática, 474 testes); o estado atual está aqui e em [DECISOES.md](DECISOES.md), D41 a D47. **Dependem de pessoa e seguem abertos:** a licença das provas do Inep (P3 e P42; o site publicado hoje exibe as imagens das questões), a licença do código (P4), a revisão dos 30 vídeos mais novos e dos textos gerados por um professor, e a gravação de um vídeo de demonstração. Lista completa em [`projeto/00-gestao/pendencias.md`](projeto/00-gestao/pendencias.md).

**Privacidade e segurança.** Cada parte tem a sua regra:
- **App local:** só aceita a própria máquina e recusa envios vindos de outros sites; a página roda sem script em linha (D28); sem telemetria; nenhum dado sai do computador, e testes comprovam que sessão, provão e interface funcionam sem rede.
- **Site hospedado:** guarda por conta o e-mail (ou o e-mail e o nome do Google), o progresso, as respostas de questões e o histórico do chat; a senha é guardada só como hash, e o site nunca vê a senha do Google. A pessoa apaga o histórico e exclui a conta em *Minha conta*. As pastas `app/` e `database/` ficam fechadas por `.htaccess`, o cookie só trafega por HTTPS e o site não tem telemetria nem recurso de terceiros além do player do YouTube em modo de privacidade e, se ligado, do login do Google. Detalhes na política de privacidade do próprio site e em [docs/METODOS.md](docs/METODOS.md).
- **IA:** a pergunta só sai para o provedor depois do **aceite** da pessoa, com guardrails contra injeção de prompt e escopo só de estudo (D39, D45) e limite de **30 respostas pagas por pessoa por dia** (D43). A chave do DeepSeek fica só no `deploy/.env` do computador do autor, nunca em arquivo versionado nem na hospedagem.

## Como funciona

![Arquitetura: Inep, importadores, SQLite do app, explicações por IA e arquivos do site no PC do autor; app local e serviço de IA no mesmo computador; site em PHP na Hostinger, que chama a IA com token e aceite](docs/img/arquitetura.svg)

Os dados são montados **uma vez**, no computador do autor: as provas e os microdados do Inep entram pelos importadores, que conferem fonte e gabarito antes de gravar. Daí saem dois caminhos. O **app local** usa o banco direto, offline. O **site** recebe, por envio manual, os arquivos exportados (lista de questões, imagens e feedback) e passa a funcionar sozinho na Hostinger. A IA de dúvidas é a única peça que continua em casa (Docker + Tailscale): sem o computador ligado, o site segue no ar e o chat avisa que a IA está fora do ar.

### O caminho do aluno no site

```mermaid
flowchart TD
    A["Aula: vídeo e texto de apoio"] --> B{"E agora?"}
    B -- "continuar" --> N["Próxima aula"]
    B -- "5 questões do assunto" --> C["Questão da prova: marca A a E"]
    C --> D["Gabarito, habilidade e link da prova no Inep"]
    D --> E["Barra de % de erro e distribuição<br/>por alternativa"]
    E --> F["Explicação do erro<br/>(IA, não revisada)"]
    F --> G["Resultado: acertou X de N"]
    G --> A
    G --> N
    A -. "dúvida, só com aceite" .-> H["Chat de IA do assunto"]
```

A barra e a explicação só aparecem **depois** que a pessoa responde (o gabarito não está na página antes). Questões sem texto utilizável, como as de figura, ficam só com a barra.

### Como os dados chegam ao site

```mermaid
flowchart TD
    R["fetch_results.py<br/>% de acerto e distribuição<br/>(microdados do Inep)"] --> G["generate_explanations.py<br/>DeepSeek, só aceita o que<br/>bate com o gabarito"]
    G --> X["exportar_feedback_questoes.py<br/>feedback_questoes.json"]
    E["export_site_questoes.py<br/>questoes.json e imagens WebP"] --> P["empacotar_hospedagem.py<br/>zip do site"]
    X --> L["Envio para a hospedagem<br/>e carga no banco do site"]
    P --> L
```

## O que tem

| Recurso | Como funciona |
|---|---|
| Motor adaptativo | Elo (dificuldade do item × habilidade do aluno) + BKT (domínio da habilidade) + revisão espaçada SM-2. Domínio efetivo = mínimo entre BKT e Elo (D9); o rating do aluno é geral + desvio por habilidade (D22). Limiares em `config/limiares.yaml` |
| Sessão de estudo (app) | Revisão vencida, explicação com a fonte da Matriz, prática por lacuna e feedback com gabarito, habilidade, fonte, porcentagem de participantes por alternativa e acerto nacional (microdados do Inep), mais a explicação gerada, rotulada |
| Questões no site | Página **Questões** e cartão "E agora?" na aula: o aluno escolhe áreas (várias) ou um assunto e responde 5, 10 ou 20 questões, com a imagem da prova, gabarito, habilidade e link da prova no Inep. O histórico é por conta; vem primeiro o que nunca fez, depois o que errou (D46, D47) |
| % de erro e explicação | Para as quatro áreas: a barra mostra quantos participantes do Enem erraram a questão e a distribuição por alternativa; **466 das 1.041 questões** têm também a explicação do erro. As demais ficam só com a barra (figura sem texto utilizável, ou explicação descartada por contradizer o gabarito) |
| Caderno de erros e agenda | Todo erro volta em intervalos crescentes, com teto diário. Plano de 7 dias recalculado a cada dia; habilidade fraca ganha mais tempo (D15) |
| Provão | Oficial (um ano do Inep), montado (inéditas) e mini-diagnóstico; **uma área por vez**, cronômetro proporcional ao Edital; relatório por habilidade (D18, D41) |
| Busca nas fontes | SQLite FTS5, local; sempre com fonte; recusa quando não há base (D20) |
| Explicações geradas | Geradas na montagem, verificadas contra o gabarito oficial, rotuladas "gerada por IA, não revisada" até uma pessoa revisar (D19) |
| Redação | Contagem de linhas e cópia, autoavaliação pelos critérios oficiais da Cartilha, IA opcional com duas leituras e nota só para provedor validado (D23) |
| IA: orquestrador e especialistas | `src/tutor/ai/` (D37): roteador de área e assunto, um especialista por assunto com RAG (FTS5 + TF-IDF + RRF), respostas salvas, recusa sem base, DeepSeek por padrão. Alimenta o **chat de dúvidas** do site e o **feedback de questão errada** do app. Segurança (D39) e escopo por evidência (D45) medidos em `eval/results/` |
| Cronograma até o Enem | O aluno informa desde quando estuda, o dia da prova, os dias da semana e o tempo por dia; o código distribui os 36 assuntos com revisões, simulados e dois provões, e a IA (só com o aceite) ajusta as prioridades. A data do Enem de 2027 no formulário é uma **estimativa** (7/11/2027) (D40) |
| Site de aulas (PHP) | `site/`: 5 áreas, 36 assuntos, 72 videoaulas do YouTube com texto de apoio, habilidades da Matriz, progresso, painel, calendário com `.ics` e link do Google Agenda, contas, modo claro/escuro. Ver [site/README.md](site/README.md) |
| Hospedagem | Dois caminhos: **hospedagem compartilhada** (PHP + SQLite, a que está no ar; [guia](deploy/HOSPEDAGEM-COMPARTILHADA.md), D44) e **contêineres Linux** com Tailscale ([guia](deploy/README.md), D38). Um comando sobe tudo no Windows (`iniciar-tudo.cmd`, D42) |
| Modo demonstração | `DEMO_MODE=1`: perfil de exemplo em memória, nada é gravado (D16) |

## Para quem está avaliando (10 minutos)

| Quero ver... | Onde |
|---|---|
| O site funcionando | <https://tutor-enem.com> (crie uma conta para responder questões) |
| O projeto em slides | [apresentação](docs/apresentacao-tutor-enem.pptx) |
| Como foi feito, método a método | [docs/METODOS.md](docs/METODOS.md) |
| As decisões e o porquê (47, incluindo as que contrariam o plano original) | [DECISOES.md](DECISOES.md) |
| De onde vem cada dado e o que sei sobre a licença | [FONTES.md](FONTES.md) e a [pesquisa de licença](projeto/08-relatorios/pesquisa-licenca.md) |
| Como cada critério foi verificado, e o que **não** foi | [verificação](projeto/07-qualidade/verificacao.md) |
| O motor contra uma regra simples, com ablation | [comparação do motor](eval/results/comparacao-motor.md) e [avaliação do sistema](eval/results/avaliacao-sistema.md) |
| A IA medida | `eval/results/ia-orquestrador.md`, `ia-seguranca.md` e `ia-escopo.md` |
| O app local funcionando | as telas abaixo, ou `python scripts/serve.py --demo` |
| Os testes | `pytest` (735, incluindo sessão, provão, API com a rede bloqueada, site de aulas, questões e pacote de hospedagem) |

## Telas do app local

Capturas do modo demonstração **sem imagens de questões** (a licença das provas ainda está em confirmação com o Inep, ver `projeto/08-relatorios/pesquisa-licenca.md`): cada questão aparece como link para a prova original no site do Inep. Com as provas montadas localmente, a questão aparece como imagem. As telas do site estão em <https://tutor-enem.com>.

| | |
|---|---|
| ![Feedback de uma questão, com as barras de porcentagem por alternativa](docs/img/estudar-feedback.png) **Estudar:** gabarito, habilidade com a fonte citada e o que os participantes do Enem marcaram | ![Agenda de 7 dias](docs/img/plano.png) **Plano:** sete dias, com revisão do caderno de erros e uma linha por habilidade |
| ![Domínio por habilidade](docs/img/dominio.png) **Domínio:** barras coloridas pelo estágio da política | ![Relatório do provão](docs/img/provao-relatorio.png) **Provão:** relatório por habilidade, comparado ao acerto nacional |
| ![Redação](docs/img/redacao.png) **Redação:** linhas, cópia, autoavaliação com os critérios do Inep | ![Celular](docs/img/estudar-celular.png) **Celular:** mesma tela, sem rolagem horizontal |

## Instalação e uso

Requer Python 3.12 (o site em PHP precisa de PHP 8.2 ou mais, com `pdo_sqlite`). A montagem do banco precisa de internet; o uso, não.

```bash
python -m venv .venv
.venv/Scripts/activate                 # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[web,ingest,dev]"

# montar o banco local (baixa provas e tabelas do Inep; leva alguns minutos)
python scripts/import_matriz.py
for ano in 2020 2021 2022 2023 2024 2025; do python scripts/fetch_inep.py --year $ano --dia1-caderno CD2; done
python scripts/import_exam.py --year todos --area todas      # Linguagens, Humanas, Natureza e Matemática

python scripts/serve.py                # app de questões em http://127.0.0.1:8000
python scripts/serve.py --demo         # demonstração (ou DEMO_MODE=1)
python scripts/plan.py --so-mostrar    # agenda de 7 dias no terminal
pytest                                 # 735 testes
```

### Levantar tudo de uma vez (D42)

No Windows, `iniciar-tudo.cmd` sobe os contêineres (Tailscale + site + IA, o link `https://tutor-enem.<rede>.ts.net`) e o sistema local (IA, site de aulas e app de questões, ligados entre si); `situacao.cmd` confere, `parar-tudo.cmd` para e `iniciar-automatico.cmd` sobe os contêineres ao entrar no Windows. Detalhes em [deploy/README.md](deploy/README.md).

**Docker só do app local** (não executei esse build nesta máquina; veja `projeto/00-gestao/pendencias.md`, P16):

```bash
docker compose up --build              # http://127.0.0.1:8000, lê o banco em ./data
DEMO_MODE=1 docker compose up --build  # demonstração
```
O banco e as imagens ficam em `./data` (fora do Git e fora da imagem). A imagem instala só `requirements-web.lock`, sem scripts de instalação do projeto.

### Colocar o site numa hospedagem compartilhada (D44, D47)

```bash
python scripts/export_site_questoes.py                       # questoes.json e imagens WebP (precisa do Pillow, extra "ingest")
python scripts/empacotar_hospedagem.py --email-admin SEU@EMAIL --dominio SEU.DOMINIO
```
O segundo comando cria `dist/tutor-enem-hospedagem.zip` (site, banco novo e administrador de senha aleatória, mostrada uma vez) e `tutor-enem-questoes.zip` (as imagens, cerca de 55 MB). O passo a passo da Hostinger, com os testes de que `app/` e `database/` ficam fechados, está em [deploy/HOSPEDAGEM-COMPARTILHADA.md](deploy/HOSPEDAGEM-COMPARTILHADA.md). `dist/` e as imagens não vão para o Git.

### Porcentagem de erro e explicação do erro (quatro áreas)

A leitura dos microdados e a geração rodam no computador do autor; a hospedagem só guarda e mostra.

```bash
# 1) % de acerto e distribuição (microdados do Inep: cerca de 400 MB por ano, lidos em fluxo do ZIP remoto)
python scripts/fetch_results.py --year 2023 --areas todas        # repita para 2020 a 2025; confere o gabarito e para se não bater
# 2) explicações (envia o texto de questões do Inep ao provedor, só com a sua confirmação)
set TUTOR_ENABLE_PROVIDERS=1 & set DEEPSEEK_API_KEY=...          # Windows; a chave só no ambiente
python scripts/generate_explanations.py --provider deepseek --areas MT,CN,CH,LC --limit 500 --confirmo-envio
# 3) arquivo para o site
python scripts/exportar_feedback_questoes.py                     # gera feedback_questoes.json
```
O passo 4, levar o `feedback_questoes.json` para a tabela `questoes_feedback` do banco do site, foi feito à mão na hospedagem; **o script de carga e o esquema dessa tabela ainda não estão no repositório** (ver Limitações). A explicação só é gravada se concordar com o gabarito oficial e sai com o rótulo "gerada por IA, não revisada". Uma nova rodada do passo 2 tenta apenas o que ainda falta.

### Chat de dúvidas e feedback com IA (opcional, D37)

```bash
# a chave do DeepSeek fica SÓ no ambiente (nunca em arquivo versionado)
set DEEPSEEK_API_KEY=...                       # Windows; em Linux/macOS: export
python scripts/build_ai_index.py               # índice por área (data/ai/), sem chamar API
site\iniciar-ia.cmd                            # sobe o serviço de IA e cria o segredo compartilhado com o site
set TUTOR_ENABLE_AI=1 && python scripts/serve.py   # o app local ganha "Explicar meu erro com IA"
python -m eval.eval_ai                         # mede roteador, recuperação, recusa, cache e custo (sem API)
python -m eval.eval_ai_security                # mede os guardrails e o escopo (sem API; com --real usa o modelo, custa uns US$ 0,05)
```
Sem a chave, o chat responde só com trechos das fontes. O aluno precisa aceitar antes de a pergunta sair do computador. Para o site hospedado usar essa IA, o perfil `TUTOR_ACESSO=publico-ia` publica só o caminho `/ai/`, protegido por token (passo 11 do guia de hospedagem). Detalhes e custos: [DECISOES.md](DECISOES.md) D37, D39, D43 e D45.

### Redação com IA (opcional)

```bash
# escolha o modelo em config/provedores.yaml, exporte a chave e o provedor da redação
export TUTOR_ENABLE_PROVIDERS=1 DEEPSEEK_API_KEY=... TUTOR_ESSAY_PROVIDER=deepseek
python scripts/serve.py
# para a nota aparecer, valide o provedor com redações de nota oficial (ver o cabeçalho do script):
python scripts/validate_essay_provider.py --provider deepseek --dataset data/redacao_validacao.yaml --confirmo-envio
```
Sem validação, a IA mostra só o feedback. O texto só sai do computador com o seu consentimento marcado na tela.

### Demo pública sem imagens de questões

```bash
python scripts/build_demo_db.py                  # data/db/demo.db: sem texto nem imagem de questões
DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py
```
Cada questão aparece como "Enem ANO, questão N" com o link da prova no site do Inep. Existe porque a licença das provas ainda não foi confirmada (`projeto/08-relatorios/pesquisa-licenca.md`).

## Estrutura

- `src/tutor/engine/`: Elo, BKT, SM-2, política e tutor adaptativo
- `src/tutor/session.py`, `agenda.py`, `exam.py`, `search.py`: sessão, agenda, provão, busca
- `src/tutor/ai/`: orquestrador, roteador, RAG por área, escopo, respostas salvas, cronograma e serviço de IA (D37, D40, D45)
- `src/tutor/generation.py`, `providers/`: geração na montagem e interface de provedores
- `src/tutor/essay.py`, `ingest/`: redação, importadores (Matriz, provas, resultados do Inep) e validador de fonte
- `src/tutor/web/`: API FastAPI e página única sem CDN; `src/tutor/demo.py`: perfil de exemplo
- `site/`: site de aulas e questões em PHP (`app/`, `public/`, `database/`); `config/site_conteudo.yaml` é a fonte do conteúdo e `scripts/export_site_seed.py` o valida e gera `site/database/semente.json`
- `deploy/`: contêineres Linux com Tailscale ([deploy/README.md](deploy/README.md)) e hospedagem compartilhada ([guia](deploy/HOSPEDAGEM-COMPARTILHADA.md)); `tutor.ps1` e os atalhos `.cmd` sobem tudo no Windows
- `config/`: `limiares.yaml` (todos os limiares), `provedores.yaml`, `ai.yaml`, `ai_regras.yaml` e `ai_glossario.yaml` (IA), `pratica_assuntos.yaml` (assunto → habilidades), `redacao_criterios.yaml`, `site_conteudo.yaml`
- `eval/`: simulador de alunos e comparação com a regra por nível, avaliação do sistema, da IA e da segurança (`eval/results/`)
- `scripts/`: baixar e importar dados, resultados e explicações, exportar para o site, empacotar a hospedagem, servir, planejar
- `tests/`: 735 testes; `test_repo_hygiene.py` e `test_deploy_files.py` vigiam segredos e o que entra no repositório
- `docs/`: [METODOS.md](docs/METODOS.md), a [apresentação](docs/apresentacao-tutor-enem.pptx) e as imagens deste README
- `FONTES.md` (fontes, licenças e pendências), `DECISOES.md` (D1 a D47), `projeto/` (plano, diário, avaliação)

## Limitações honestas

- **Licença das provas do Inep: "a confirmar".** As páginas do Inep trazem CC BY-ND 3.0 e os PDFs não trazem aviso. O **repositório** não contém PDFs, imagens de questões nem o banco, mas o **site publicado** exibe as imagens das 1.041 questões (D47); a decisão de mantê-las é do autor (P42), que também decide se envia o pedido de autorização ao Inep (P25).
- **A tabela `questoes_feedback` e o script que a carrega não estão no repositório.** O código que lê a tabela (`site/app/pratica.php`) está, mas o esquema e o carregador foram aplicados à mão na hospedagem; quem instalar o site do zero não terá a barra de % de erro nem a explicação até isso ser versionado.
- Pré-requisitos entre habilidades e vídeos curados por habilidade só existem para Matemática; em Linguagens ficam de fora as 5 questões de língua estrangeira de cada ano. A ligação **assunto → habilidades** das outras três áreas é uma sugestão minha, não conferida por professor (D46).
- A nota do provão é a porcentagem de acertos; a nota TRI do Inep não é reproduzível e não é estimada. O provão é de **uma área por vez** (45 questões, 150 min, proporcional ao Edital 2023), não um dia inteiro.
- A nota de redação por IA só aparece para provedor validado contra redações com nota oficial, e nenhum foi validado. Os manuais dos corretores têm aviso de sigilo e não são usados.
- Das 1.041 questões, 466 têm explicação do erro, **geradas por IA e não revisadas por uma pessoa**; as figuras, gráficos e tabelas continuam só como imagem (sem OCR).
- Os 72 vídeos foram escolhidos por busca: **42 foram assistidos e aprovados pelo autor** e **30 ainda não** (aparecem como "sugeridos"). Nenhum passou por professor e a duração não foi anotada. Os textos de apoio foram escritos para o projeto e também não foram revisados.
- O chat de IA do site hospedado depende do computador do autor ligado, com o Docker aberto; **a chamada da Hostinger até o Tailscale não foi verificada** de ponta a ponta (D44).
- Não há aluno real nos testes: a eficácia pedagógica só foi medida em alunos simulados (`projeto/07-qualidade/avaliacao-motor.md`). A qualidade das respostas da IA não foi avaliada por professor.

## Licença

A licença do **código** ainda não foi escolhida (P4); até lá, o repositório está sem licença de uso definida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
