# Tutor adaptativo para o Enem (MVP)

Tutor individual para o Enem que acompanha o aluno por habilidade, aumenta a dificuldade de forma gradual e só mostra conteúdo com **fonte oficial citada**. Funciona **offline**, sem GPU e sem IA generativa. Recursos de IA e internet são opcionais e ficam atrás de flags.

> **Estado: em construção (Fatia 1 de 6).** Já existem o esquema do banco e o validador de fonte. O motor adaptativo, a sessão de estudo, a agenda e o provão ainda não foram feitos.

**Privacidade:** o app é local e offline. Não há telemetria e nenhum dado sai do seu computador. Chaves de API, quando você optar por usar um provedor, ficam só no seu dispositivo.

## Instalação (desenvolvimento)

Requer Python 3.12.

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
pytest
```

## Estrutura

- `src/tutor/db.py`: esquema SQLite e inserções com trava de fonte
- `src/tutor/ingest/validator.py`: validador de fonte (bloqueia registro sem origem)
- `tests/`: testes automatizados
- `FONTES.md`: fontes, licenças e pendências
- `DECISOES.md`: decisões do projeto
- `projeto/`: documentação do método (plano, fases, riscos)

## Licença

A licença do código ainda não foi escolhida. Os dados do Inep seguem os termos descritos em [FONTES.md](FONTES.md).
