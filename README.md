# Tutor adaptativo para o Enem (MVP)

Tutor individual de **Matemática** para o Enem. Acompanha o aluno por habilidade da Matriz de Referência, aumenta a dificuldade de forma gradual, organiza uma agenda de 7 dias, aplica provões e só mostra conteúdo com **fonte citada**. Funciona **offline**, sem GPU e sem IA generativa. Recursos de IA e internet são opcionais e ficam desligados por padrão.

> **Estado (Fatia 6 de 6, com pendências suas):** motor, sessão, agenda, provão, busca, interface web, modo demonstração, interface de provedores e geração na montagem estão prontos e testados (334 testes). O relatório final com números está em `projeto/08-relatorios/relatorio-final.md`; faltam a demo hospedada e o vídeo (dependem de licença, hospedagem e gravação). Itens que dependem de pessoa e ainda estão abertos (licença das provas, curadoria de vídeos, pré-requisitos, revisão de textos gerados) estão em `projeto/00-gestao/pendencias.md`. Só a área de Matemática foi construída. A redação tem as três camadas (com os critérios e as orientações da Cartilha do Inep; os manuais dos corretores têm aviso de sigilo e não são usados), mas a correção por IA nunca foi executada com modelo real.

**Privacidade:** o app é local e offline. Não há telemetria e nenhum dado sai do seu computador. Provedores de geração só ligam se você mandar (`TUTOR_ENABLE_PROVIDERS=1`), a chave fica só em variável de ambiente e texto do aluno nunca vai a uma API sem o seu consentimento. Há testes que comprovam que a sessão, o provão e a interface funcionam sem acesso à rede.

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
| Vídeos | Catálogo curado por pessoa, só link e minutagem; hoje vazio (D17) |
| Modo demonstração | `DEMO_MODE=1`: perfil de exemplo em memória, nada é gravado (D16) |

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
pytest                                 # 334 testes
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
- `config/`: `limiares.yaml` (todos os limiares), `redacao_criterios.yaml` (texto oficial do Inep), `provedores.yaml`, `prerequisitos_mt.yaml` e `videos_mt.yaml` (a preencher por você)
- `eval/`: simulador de alunos e comparação com a regra por nível (`python -m eval.run_comparison`) e avaliação do sistema no banco real (`python -m eval.eval_system`) e `python -m eval.multiskill` (habilidade compartilhada)
- `scripts/`: baixar e importar dados, servir, planejar, gerar explicações
- `FONTES.md` (fontes, licenças e pendências), `DECISOES.md` (D1 a D25), `projeto/` (plano, diário, avaliação)

## Limitações honestas

- Só Matemática. O "dia de prova" é a prova de Matemática (45 questões, 150 min, proporcional ao Edital 2023).
- A nota do provão é a porcentagem de acertos; a nota TRI do Inep não é reproduzível e não é estimada.
- A nota de redação por IA só aparece para provedor validado contra redações com nota oficial, e nenhum foi validado.
- A licença das provas do Inep está "A CONFIRMAR": o repositório público não deve conter PDFs, imagens nem o banco.
- Não há aluno real nos testes: a eficácia pedagógica só foi medida em alunos simulados (`projeto/07-qualidade/avaliacao-motor.md`).

## Licença

A licença do código ainda não foi escolhida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
