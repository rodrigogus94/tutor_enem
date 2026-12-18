# Roteiro da demonstração (3 a 5 minutos, com corte de internet)

Preparação: banco montado, `python scripts/serve.py --demo`, navegador em tela cheia, janela de rede (Wi-Fi) à mão. O modo demonstração começa com um aluno de exemplo (4 dias de histórico, 41 revisões vencidas) e não grava nada.

| Tempo | O que mostrar | O que dizer |
|---|---|---|
| 0:00 a 0:25 | Aba **Estudar**: resumo do dia e a primeira questão | "Tutor de Matemática do Enem. Tudo roda no computador, sem conta. As questões são provas reais do Inep, 2020 a 2025." |
| 0:25 a 1:00 | Responder uma questão errada. Mostrar o feedback: gabarito, habilidade, **fonte citada** | "Todo conteúdo tem fonte: aqui o texto da Matriz de Referência, com documento, página e data de acesso." |
| 1:00 a 1:30 | Responder certo; mostrar o domínio estimado subindo; aba **Domínio** | "O motor combina Elo e BKT. A dificuldade só sobe quando as duas medidas concordam, para não declarar domínio falso." |
| 1:30 a 2:10 | **Cortar a internet** (desligar o Wi-Fi) e continuar a sessão; abrir **Plano** | "Agora sem internet. Nada muda: a sessão, a agenda e o caderno de erros são locais. Os vídeos, quando existem, só aparecem online." |
| 2:10 a 2:50 | Aba **Plano**: sete dias, revisões com teto, habilidade mais fraca com mais tempo | "A agenda se recalcula todo dia. Revisões têm teto para não engolir o conteúdo novo." |
| 2:50 a 3:30 | Aba **Provão**: iniciar o mini-diagnóstico, marcar 3 questões, **F5**, encerrar, mostrar o relatório | "Cronômetro proporcional ao Edital. O relatório mostra onde melhorar e já replaneja a agenda." |
| 3:30 a 4:00 | Aba **Buscar**: "porcentagem" (com fonte) e "quem descobriu o Brasil" (recusa) | "Se não há base nas fontes, ele recusa em vez de inventar." |
| 4:00 a 4:40 | Terminal: `pytest` (253 testes) e `python -m eval.run_comparison` (tabela) | "Testado, inclusive com a rede bloqueada. Em alunos simulados, o motor declara domínio com precisão de 0,88 a 1,00 contra 0,29 de uma regra simples. Os limites estão no relatório." |
| 4:40 a 5:00 | Tela do relatório final (seção 1) | "O que falta: licença das provas, piloto com alunos reais, vídeos curados." |

Cuidados na gravação: não mostrar chaves nem variáveis de ambiente; ligar a internet de novo antes de encerrar; se mostrar imagens de provas em vídeo público, a questão da licença (P3) vale para o vídeo também.
