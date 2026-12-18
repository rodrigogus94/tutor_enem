# Habilidade compartilhada: efeito medido em vários assuntos (gerado por `python -m eval.multiskill`)

30 assuntos com 9 questões cada (como o banco real), alunos simulados com habilidade geral e desvio por assunto. Calibração na semente 1 (60 alunos); avaliação na semente 2026 (150 alunos). **Alunos simulados, não reais.**

## Calibração do peso (semente 1)

| Peso do geral | Encolhimento | Correlação do domínio (70 resp.) | (140) | Log-loss das sondas | AUC das sondas | Acerto nas 3 primeiras |
|---|---|---|---|---|---|---|
| 0.0 | 0.0 | 0.595 | 0.676 | 0.671 | 0.711 | 0.579 |
| 0.0 | 0.02 | 0.595 | 0.678 | 0.671 | 0.711 | 0.582 |
| 0.25 | 0.0 | 0.637 | 0.679 | 0.650 | 0.711 | 0.600 |
| 0.25 | 0.02 | 0.635 | 0.674 | 0.650 | 0.711 | 0.600 |
| 0.5 | 0.0 | 0.639 | 0.669 | 0.651 | 0.710 | 0.610 |
| 0.5 | 0.02 | 0.640 | 0.669 | 0.651 | 0.709 | 0.610 |
| 0.75 | 0.0 | 0.638 | 0.678 | 0.656 | 0.707 | 0.609 |
| 0.75 | 0.02 | 0.637 | 0.672 | 0.657 | 0.707 | 0.610 |

Escolhido: peso 0.25, sem encolhimento (o encolhimento não ajudou).

## Avaliação (semente de avaliação), por tamanho do desvio entre assuntos

| Desvio entre assuntos (sigma) | Variante | Correlação do domínio com o verdadeiro (70 / 140 / 250 respostas) | Log-loss das sondas | AUC das sondas | Acerto nas 3 primeiras |
|---|---|---|---|---|---|
| 0.3 | independente | 0.684 / 0.785 / 0.641 | 0.659 | 0.714 | 0.584 |
| 0.3 | compartilhada | 0.761 / 0.809 / 0.644 | 0.639 | 0.713 | 0.597 |
| 0.6 | independente | 0.592 / 0.670 / 0.601 | 0.662 | 0.711 | 0.582 |
| 0.6 | compartilhada | 0.642 / 0.691 / 0.610 | 0.644 | 0.710 | 0.596 |
| 1.0 | independente | 0.519 / 0.563 / 0.575 | 0.670 | 0.705 | 0.585 |
| 1.0 | compartilhada | 0.547 / 0.562 / 0.577 | 0.656 | 0.701 | 0.599 |
