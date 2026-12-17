# Tutor adaptativo para o Enem (MVP)

Tutor individual para o Enem que acompanha o aluno por habilidade, aumenta a dificuldade de forma gradual e só mostra conteúdo com **fonte oficial citada**. Funciona **offline**, sem GPU e sem IA generativa. Recursos de IA e internet são opcionais e ficam atrás de flags.

> **Estado: em construção (Fatia 4 de 6).** Há 265 questões de Matemática (2020 a 2025) com habilidade oficial e uma sessão de estudo adaptativa, que roda offline e guarda o progresso no banco local. O motor adaptativo (Elo, BKT, SM-2, política) e o simulador de avaliação estão prontos e testados (ver `projeto/07-qualidade/avaliacao-motor.md`). Já existem o esquema do banco, o validador de fonte, as 30 habilidades de Matemática da Matriz e a importação de uma prova (Enem 2023, 44 questões de Matemática). A agenda dinâmica de 7 dias (`scripts/plan.py`) está pronta. A interface web, os vídeos e o provão ainda não foram feitos.

**Privacidade:** o app é local e offline. Não há telemetria e nenhum dado sai do seu computador. Chaves de API, quando você optar por usar um provedor, ficam só no seu dispositivo.

## Instalação (desenvolvimento)

Requer Python 3.12.

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[ingest,dev]"
pytest
```

Montar o banco local (requer internet só nesta etapa; o app em si é offline):

```bash
python scripts/fetch_inep.py --year 2023   # (repita para 2020 a 2025) baixa prova, gabarito e tabela de itens
python scripts/import_matriz.py            # habilidades de Matemática
python scripts/import_exam.py --year 2023  # (repita para cada ano) questões, com imagem e habilidade oficial
```

## Estrutura

- `src/tutor/db.py`: esquema SQLite e inserções com trava de fonte
- `src/tutor/ingest/`: validador de fonte, leitor da Matriz, extrator de PDF do Inep, importador de provas
- `src/tutor/knowledge/prereqs.py`: pré-requisitos entre habilidades (revisados à mão)
- `scripts/`: baixar dados do Inep, importar a Matriz e as provas, carregar pré-requisitos
- `config/prerequisitos_mt.yaml`: grafo de pré-requisitos de Matemática (a preencher)
- `src/tutor/session.py`: sessão de estudo (motor + banco + caderno de erros)
- `src/tutor/engine/`: Elo, BKT, revisão espaçada (SM-2), política e tutor adaptativo
- `config/limiares.yaml`: todos os limiares do motor
- `eval/`: simulador de alunos e comparação com a regra por nível (`python -m eval.run_comparison`)
- `tests/`: testes automatizados
- `FONTES.md`: fontes, licenças e pendências
- `DECISOES.md`: decisões do projeto
- `projeto/`: documentação do método (plano, fases, riscos)

## Licença

A licença do código ainda não foi escolhida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
