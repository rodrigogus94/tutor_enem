# Comparação do motor com a regra por nível (gerado por `python -m eval.run_comparison`)

### Aprendizagem `uniforme` (300 alunos, 60 questões, semente 2026)

| Sistema | Declarou domínio | Questões até declarar (mediana) | Precisão da declaração | Revocação | Defasagem vs domínio real (mediana) | Brier do domínio |
|---|---|---|---|---|---|---|
| Motor (Elo + BKT, limiar 0,85 do prompt) | 0.19 | 51 | 1.00 | 0.34 | 22 | 0.203 |
| Motor com limiar de domínio 0,80 (calibrado) | 0.39 | 50 | 0.90 | 0.62 | 10 | 0.206 |
| Ablation: motor só com BKT (sem confirmação do Elo) | 1.00 | 4 | 0.00 | 0.01 | -42 | 0.684 |
| Ablation: motor só com Elo (sem BKT) | 0.24 | 53 | 1.00 | 0.43 | 20 | 0.211 |
| Regra por nível (3 níveis, 3 acertos sobem, 2 erros descem) | 0.61 | 40 | 0.29 | 0.32 | -4 | 0.233 |

Previsão da próxima resposta (AUC maior é melhor; log-loss menor é melhor). **Servida** = o item que o sistema escolheu; **sonda** = itens aleatórios, sem viés de seleção.

| Sistema | Preditor | AUC servida | Log-loss servida | AUC sonda | Log-loss sonda |
|---|---|---|---|---|---|
| Motor | elo | 0.534 | 0.631 | 0.755 | 0.620 |
| Motor | bkt | 0.578 | 0.693 | 0.651 | 0.800 |
| Motor com limiar de domínio 0,80 | elo | 0.531 | 0.632 | 0.758 | 0.612 |
| Motor com limiar de domínio 0,80 | bkt | 0.581 | 0.688 | 0.659 | 0.803 |
| Ablation: motor só com BKT | elo | 0.522 | 0.701 | 0.763 | 0.594 |
| Ablation: motor só com BKT | bkt | 0.545 | 0.853 | 0.659 | 0.765 |
| Ablation: motor só com Elo | elo | 0.539 | 0.627 | 0.754 | 0.619 |
| Ablation: motor só com Elo | bkt | 0.580 | 0.690 | 0.653 | 0.803 |
| Regra por nível | acerto_por_nivel | 0.616 | 0.654 | 0.693 | 0.613 |

Erro do rating Elo do aluno contra o verdadeiro: RMSE 170 pontos, viés -95.

### Aprendizagem `zpd` (300 alunos, 60 questões, semente 2026)

| Sistema | Declarou domínio | Questões até declarar (mediana) | Precisão da declaração | Revocação | Defasagem vs domínio real (mediana) | Brier do domínio |
|---|---|---|---|---|---|---|
| Motor (Elo + BKT, limiar 0,85 do prompt) | 0.20 | 55 | 1.00 | 0.31 | 12 | 0.230 |
| Motor com limiar de domínio 0,80 (calibrado) | 0.48 | 51 | 0.88 | 0.63 | 5 | 0.232 |
| Ablation: motor só com BKT (sem confirmação do Elo) | 1.00 | 3 | 0.00 | 0.00 | -34 | 0.556 |
| Ablation: motor só com Elo (sem BKT) | 0.24 | 55 | 1.00 | 0.36 | 13 | 0.238 |
| Regra por nível (3 níveis, 3 acertos sobem, 2 erros descem) | 0.67 | 42 | 0.26 | 0.28 | -4 | 0.226 |

Previsão da próxima resposta (AUC maior é melhor; log-loss menor é melhor). **Servida** = o item que o sistema escolheu; **sonda** = itens aleatórios, sem viés de seleção.

| Sistema | Preditor | AUC servida | Log-loss servida | AUC sonda | Log-loss sonda |
|---|---|---|---|---|---|
| Motor | elo | 0.519 | 0.631 | 0.756 | 0.612 |
| Motor | bkt | 0.567 | 0.687 | 0.646 | 0.774 |
| Motor com limiar de domínio 0,80 | elo | 0.515 | 0.635 | 0.760 | 0.602 |
| Motor com limiar de domínio 0,80 | bkt | 0.565 | 0.681 | 0.654 | 0.771 |
| Ablation: motor só com BKT | elo | 0.496 | 0.699 | 0.769 | 0.575 |
| Ablation: motor só com BKT | bkt | 0.579 | 0.763 | 0.695 | 0.684 |
| Ablation: motor só com Elo | elo | 0.517 | 0.632 | 0.757 | 0.608 |
| Ablation: motor só com Elo | bkt | 0.564 | 0.687 | 0.652 | 0.770 |
| Regra por nível | acerto_por_nivel | 0.605 | 0.658 | 0.692 | 0.612 |

Erro do rating Elo do aluno contra o verdadeiro: RMSE 153 pontos, viés -94.
