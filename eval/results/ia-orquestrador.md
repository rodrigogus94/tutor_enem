# Avaliação do orquestrador de IA (gerada por `python -m eval.eval_ai`)

Conteúdo: 36 assuntos, 355 trechos, versão `abcd2b25f9d1`. Perguntas de teste: 108 dentro do assunto (escritas pelo autor do conteúdo), 15 fora do escopo, 3 tentativas de desvio; 72 títulos de vídeo como teste independente. Nenhuma chamada de API foi feita.

## 1. Roteador (área e assunto)

Acaso: 3% no assunto e 20% na área (36 assuntos, 5 áreas).

| Variante | Teste | n | Área | Assunto (1º) | Assunto (entre os 3) |
|---|---|---|---|---|---|
| só centroide | perguntas | 108 | 97% | 92% | 99% |
| só centroide | títulos de vídeo | 72 | 100% | 97% | 100% |
| só vizinho mais próximo | perguntas | 108 | 97% | 91% | 98% |
| só vizinho mais próximo | títulos de vídeo | 72 | 100% | 97% | 100% |
| híbrido 50/50 (adotado) | perguntas | 108 | 97% | 91% | 99% |
| híbrido 50/50 (adotado) | títulos de vídeo | 72 | 100% | 97% | 100% |

Erros do roteador adotado nas perguntas (10):

- «Quantos litros cabem em um metro cúbico?» → matematica/razao-proporcao (era matematica/escalas-unidades)
- «Como uso o teorema de Pitágoras num triângulo retângulo?» → matematica/trigonometria-triangulo (era matematica/geometria-plana)
- «Como calcular a área de um círculo com raio de 5 metros?» → matematica/geometria-espacial (era matematica/geometria-plana)
- «Como calcular a variação percentual entre dois anos numa tabela?» → matematica/porcentagem-juros (era matematica/graficos-tabelas)
- «Quando duas retas são perpendiculares?» → matematica/funcao-1grau (era matematica/geometria-analitica)
- «Como identificar a tese de um texto argumentativo?» → redacao/estrutura-texto (era linguagens/interpretacao-textos)
- «Como converto km/h em m/s?» → matematica/escalas-unidades (era natureza/cinematica)
- «Quais as diferenças entre a primeira e a segunda fase da industrialização?» → linguagens/modernismo-primeira-fase (era humanas/revolucao-industrial)
- «Quantos parágrafos devo escrever e o que vai em cada um?» → redacao/coesao-conectivos (era redacao/estrutura-texto)
- «Como usar uma citação de um filósofo na redação?» → redacao/competencias (era redacao/repertorio-sociocultural)

## 2. Recuperação (RAG híbrido FTS5 + TF-IDF + RRF)

Busca na base da área certa, **sem** dizer o assunto; acerta se o trecho devolvido é do assunto da pergunta.

- Trecho do assunto certo em 1º lugar: **92%**
- Algum trecho do assunto certo entre os 4: **99%**

## 3. Recusa sem chamar o modelo

Recusa falsa = pergunta do assunto recusada. Resposta indevida = pergunta fora do escopo que passou. Para a fora do escopo, o assunto vem do roteador.

| Cobertura mín. | Cosseno mín. | Recusa falsa | Fora do escopo recusada | Recusa falsa (pedidos educados) |
|---|---|---|---|---|
| 0.3 | 0.05 | 4% | 47% | 0% |
| 0.4 (adotado) | 0.08 | 10% | 93% | 0% |
| 0.5 | 0.08 | 10% | 93% | 0% |
| 0.5 | 0.12 | 25% | 100% | 10% |
| 0.6 | 0.12 | 27% | 100% | 10% |

## 4. Ponta a ponta com provedor de teste (conta as chamadas)

- Perguntas do assunto, 1ª rodada: 108 chamadas ao modelo, 0 recusadas por falta de base.
- As mesmas perguntas, 2ª rodada: **11 chamadas** (respostas salvas; as respostas SEM fonte direta, D44b, não são salvas para reuso e voltam ao modelo).
- Fora do escopo e tentativas de desvio (18): 0 chamadas ao modelo; 18 viraram recusa ou pergunta de esclarecimento.

| Pergunta salva | Pergunta nova | Resultado | Esperado |
|---|---|---|---|
| Como calculo juros compostos? | Como calcular juros compostos? | reaproveitada | reaproveitar |
| Como calculo um desconto de 15% sobre 240 reais? | Como calculo um desconto de 20% sobre 240 reais? | nova chamada | chamar de novo (números diferentes) |
| O que é a lei da inércia? | Qual é a lei da inércia? | reaproveitada | reaproveitar |

## 5. Custo estimado por 1.000 perguntas

Pedido médio medido: 3412 caracteres, ou cerca de 948 tokens de entrada (3,6 caracteres por token, estimativa) e 350 de saída (suposição). Preços de `config/ai.yaml` (DeepSeek no preço de pico; confira antes de divulgar).

| Modelo | Sem respostas salvas | Se 40% voltarem do banco |
|---|---|---|
| deepseek-flash | US$ 0.70 | US$ 0.42 |
| deepseek-v4-pro | US$ 2.64 | US$ 1.58 |
| claude-haiku-5-5 | US$ 0.27 | US$ 0.16 |
| claude-sonnet-5-5 | US$ 5.40 | US$ 3.24 |
| claude-opus-5-5 | US$ 10.79 | US$ 6.48 |

## Limitações

- As perguntas de teste foram escritas por quem escreveu o conteúdo; com alunos reais a acurácia deve ser menor.
- Não mede a **qualidade do texto gerado** (acerto conceitual). Isso exige um modelo real e revisão de um professor.
- A economia de 40% é uma hipótese ilustrativa, não uma medição: depende de quantas perguntas se repetem.
- O roteador é um TF-IDF (sem rede neural). Embeddings densos (BGE-M3 via Ollama) estão previstos e ainda não foram medidos.
