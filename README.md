# Tutor adaptativo para o Enem (MVP)

Tutor individual de **Matemática** para o Enem. Acompanha o aluno por habilidade da Matriz de Referência, aumenta a dificuldade de forma gradual, organiza uma agenda de 7 dias, aplica provões e só mostra conteúdo com **fonte citada**. Funciona **offline**, sem GPU e sem IA generativa. Recursos de IA e internet são opcionais e ficam desligados por padrão.

> **Estado (Fatia 6 de 6, com pendências suas):** motor, sessão, agenda, provão, busca, interface web, modo demonstração, interface de provedores e geração na montagem estão prontos e testados (335 testes). O relatório final com números está em `projeto/08-relatorios/relatorio-final.md`; faltam a demo hospedada e o vídeo (dependem de licença, hospedagem e gravação). Itens que dependem de pessoa e ainda estão abertos (licença das provas, curadoria de vídeos, pré-requisitos, revisão de textos gerados) estão em `projeto/00-gestao/pendencias.md`. Só a área de Matemática foi construída. A redação tem as três camadas (com os critérios e as orientações da Cartilha do Inep; os manuais dos corretores têm aviso de sigilo e não são usados), mas a correção por IA nunca foi executada com modelo real.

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
| Site de aulas (PHP) | `site/`: 42 videoaulas do YouTube organizadas por área > assunto, com as habilidades da Matriz, progresso e painel que lê o plano e os provões deste app. Vídeos assistidos e aprovados pelo autor, não por um professor (D29). Ver [site/README.md](site/README.md). Tem **calendário** com .ics e link do Google Agenda (D31) |
| Modo demonstração | `DEMO_MODE=1`: perfil de exemplo em memória, nada é gravado (D16) |

## Para quem está avaliando (10 minutos)

| Quero ver... | Onde |
|---|---|
| O resultado, com números e limites ditos com franqueza | [relatório final](projeto/08-relatorios/relatorio-final.md) (resumo na seção 1) |
| Como cada critério foi verificado, e o que **não** foi | [verificação](projeto/07-qualidade/verificacao.md) |
| As decisões e o porquê (29, incluindo as que contrariam o plano original) | [DECISOES.md](DECISOES.md) |
| De onde vem cada dado e o que sei sobre a licença | [FONTES.md](FONTES.md) e a [pesquisa de licença](projeto/08-relatorios/pesquisa-licenca.md) |
| O motor contra uma regra simples, com ablation | [comparação do motor](eval/results/comparacao-motor.md) e [avaliação do sistema](eval/results/avaliacao-sistema.md) |
| O app funcionando | as telas abaixo, ou `python scripts/serve.py --demo` |
| Os testes | `pytest` (474, incluindo sessão, provão, API com a rede bloqueada e o site de aulas) |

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
for ano in 2020 2021 2022 2023 2024 2025; do python scripts/fetch_inep.py --year $ano; python scripts/import_exam.py --year $ano; done

python scripts/serve.py                # http://127.0.0.1:8000
python scripts/serve.py --demo         # demonstração (ou DEMO_MODE=1)
python scripts/plan.py --so-mostrar    # agenda de 7 dias no terminal
pytest                                 # 335 testes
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

## Estrutura

- `src/tutor/engine/`: Elo, BKT, SM-2, política e tutor adaptativo
- `src/tutor/session.py`, `agenda.py`, `exam.py`, `search.py`: sessão, agenda, provão, busca
- `src/tutor/generation.py`, `providers/`: geração na montagem e interface de provedores
- `src/tutor/essay.py`, `ingest/redacao.py`: redação (linhas, cópia, autoavaliação, IA) e critérios oficiais
- `src/tutor/ingest/`, `knowledge/`: validador de fonte, importadores (Matriz, provas), pré-requisitos e vídeos
- `src/tutor/web/`: API FastAPI e página única sem CDN; `src/tutor/demo.py`: perfil de exemplo
- `site/`: site de aulas em PHP (área > assunto > vídeo, progresso, admin); `config/site_conteudo.yaml` é a fonte do conteúdo e `src/tutor/site_seed.py` + `scripts/export_site_seed.py` o validam e geram `site/database/semente.json`
- `config/`: `limiares.yaml` (todos os limiares), `redacao_criterios.yaml` (texto oficial do Inep), `provedores.yaml`, `prerequisitos_mt.yaml` e `videos_mt.yaml` (a preencher por você)
- `eval/`: simulador de alunos e comparação com a regra por nível (`python -m eval.run_comparison`) e avaliação do sistema no banco real (`python -m eval.eval_system`) e `python -m eval.multiskill` (habilidade compartilhada)
- `scripts/`: baixar e importar dados, servir, planejar, gerar explicações
- `FONTES.md` (fontes, licenças e pendências), `DECISOES.md` (D1 a D29), `projeto/` (plano, diário, avaliação)

## Limitações honestas

- Só Matemática. O "dia de prova" é a prova de Matemática (45 questões, 150 min, proporcional ao Edital 2023).
- A nota do provão é a porcentagem de acertos; a nota TRI do Inep não é reproduzível e não é estimada.
- A nota de redação por IA só aparece para provedor validado contra redações com nota oficial, e nenhum foi validado.
- A licença das provas do Inep está "A CONFIRMAR": o repositório público não deve conter PDFs, imagens nem o banco.
- As questões **como texto** (D30) são um protótipo local: 85% das 270 saem sem sinal de risco, o resto cai na imagem original; gráficos, tabelas e equações com fração continuam imagem (sem OCR). O texto das provas não vai ao repositório nem à demo pública.
- Os 72 vídeos do site de aulas foram escolhidos por busca. Os **42 primeiros foram assistidos e aprovados pelo autor** e os **30 mais recentes ainda não foram revisados** (aparecem como "sugeridos"). Nenhum passou por um professor, e a duração não foi anotada. Os textos de apoio de cada assunto foram escritos para o projeto e também não foram revisados por um professor. A ligação assunto > habilidade é uma sugestão. Só Matemática tem as habilidades da Matriz importadas.
- Não há aluno real nos testes: a eficácia pedagógica só foi medida em alunos simulados (`projeto/07-qualidade/avaliacao-motor.md`).

## Licença

A licença do código ainda não foi escolhida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
