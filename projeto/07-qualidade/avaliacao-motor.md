# Avaliação do motor adaptativo (Fatia 3)

**Versão:** 1.0 · **Data:** 17/12/2026 · **Status:** Rascunho para revisão do Rodrigo
Reproduzir: `python -m eval.run_comparison` (tabelas completas em [eval/results/comparacao-motor.md](../../eval/results/comparacao-motor.md), dados em `comparacao-motor.json`).

## 1. O que foi construído
- **Elo por habilidade**, **BKT**, **SM-2** atrás de uma interface (`Scheduler`, trocável por FSRS), **política de decisão** e **tutor adaptativo em memória**, todos com limiares em `config/limiares.yaml`.
- **Simulador de alunos** (`eval/`) que compara o motor com uma **regra por nível** (3 níveis; 3 acertos sobem, 2 erros descem; domínio com 3 acertos seguidos no nível mais alto).
- 127 testes automatizados. O motor foi escrito com testes primeiro, com valores conferidos à mão (por exemplo, BKT: 0,20 → 0,60 após um acerto).

## 2. Achado principal: BKT sozinho gera "domínio" falso
O seletor de itens mantém o aluno em ~65% de acerto, por construção (faixa 0,60 a 0,70). O BKT não enxerga a dificuldade do item e interpreta 65% de acertos como domínio. Resultado com os valores iniciais do prompt: **domínio declarado após 3 a 4 questões, com precisão de 0%** (alunos que de fato dominam a habilidade só aparecem por volta da questão 45). Calibrar os parâmetros do BKT não resolveu: o melhor conjunto da grade também declarava ~30 questões antes da hora.

**Correção adotada (D9):** o domínio efetivo passa a ser o **menor entre o BKT e a P(acerto) do Elo no item típico da habilidade** (mediana dos ratings dos itens). O Elo considera a dificuldade e funciona como segunda confirmação. Não criou nenhum limiar novo. O comportamento está coberto por teste (`test_mastery_needs_both_bkt_and_elo_evidence`).

## 3. Resultados (semente de avaliação 2026, 300 alunos, 60 questões; calibração na semente 1)

| Sistema | Declarou domínio | Precisão da declaração | Revocação | Defasagem vs domínio real (mediana, em questões) |
|---|---|---|---|---|
| Motor, limiar 0,85 (prompt) | 19% a 20% | **1,00** | 0,31 a 0,34 | +22 (uniforme), +12 (zpd) |
| Motor, limiar 0,80 (calibrado) | 39% a 48% | 0,88 a 0,90 | **0,62 a 0,63** | +10 (uniforme), +5 (zpd) |
| Ablation: só BKT | 100% | 0,00 | 0,00 a 0,01 | −42 / −34 (declara cedo demais) |
| Regra por nível | 61% a 67% | 0,26 a 0,29 | 0,28 a 0,32 | −4 |

Previsão da próxima resposta em **itens-sonda aleatórios** (sem viés de seleção):

| Preditor | AUC | Log-loss |
|---|---|---|
| Elo | **0,755** | **0,61 a 0,62** |
| Regra por nível (acerto no nível) | 0,693 | 0,61 |
| BKT | 0,65 | 0,77 a 0,80 |

## 4. O que os números sustentam
- O motor **não declara domínio falso** com o portão do Elo (precisão 0,88 a 1,00), enquanto a regra por nível erra cerca de 3 em cada 4 declarações.
- O **Elo prevê melhor** que a regra por nível e que o BKT quando se mede em itens aleatórios.
- O limiar **0,80** equilibra melhor precisão e revocação que 0,85, e isso se confirmou numa semente diferente da calibração.
- O portão do Elo é necessário (o ablation mostra o motivo em números).

## 5. O que os números NÃO sustentam (leia antes de citar)
- **Não há evidência de que o motor ensine mais rápido.** Na aprendizagem `uniforme` ela independe do sistema; na `zpd` o tempo até o domínio real foi parecido (47 contra 45 questões). Só mediu-se a qualidade da estimativa e da decisão.
- **No Brier do domínio o motor empata com a regra por nível** (0,203 contra 0,233 no `uniforme`; 0,230 contra 0,226 no `zpd`).
- **Nos itens efetivamente servidos o AUC do Elo é ~0,52** (a regra por nível faz 0,61). É consequência da seleção, que iguala a probabilidade de acerto e tira o poder de discriminar. Por isso a medida foi feita também com sondas. Os dois resultados estão no relatório.
- O **rating Elo do aluno tem viés de −95 pontos** (RMSE 150 a 170) em relação ao verdadeiro. Ele subestima o aluno e é parte da razão do atraso na declaração.
- O motor ficou **conservador**: no limiar do prompt (0,85) só declara cerca de um terço dos alunos que dominaram.

## 6. Limites de validade
- O aluno simulado é um **modelo**, não gente. Os parâmetros do simulador (acerto ao acaso 0,20, deslize 0,05, ganho por questão, ruído de calibração dos itens 0,30) são suposições registradas em `parametros` do JSON.
- A calibração (limiar, BKT, K) foi feita no mesmo simulador. Com alunos reais, os valores precisam ser recalibrados.
- O banco do simulador tem 120 itens sintéticos. **O banco real tem 1 a 2 itens por habilidade (44 no total)**: nessas condições o motor não consegue selecionar por faixa nem ficar vários passos na mesma habilidade. Importar mais anos de prova é requisito para a demonstração.
- A explicação e o vídeo (ações "explicar" e "vídeo") não são simulados; ambos os sistemas recebem o mesmo tratamento.

## 7. Decisões que dependem do Rodrigo
1. **Adotar o limiar de domínio 0,80** em `config/limiares.yaml` (hoje está 0,85, como no prompt)? Recomendo adotar: melhora a revocação em ~30 pontos percentuais com precisão de ~90%.
2. Testar depois (no ablation da Fatia 6) uma faixa-alvo mais difícil, já que no modelo `zpd` itens mais desafiadores levaram ao domínio real mais depressa.
