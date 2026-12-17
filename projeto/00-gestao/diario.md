# Diário do projeto

## 17/12/2026
- Fase 0 aprovada (v1.0). Plano 0.1 aprovado. Área inicial do MVP: **Matemática**.
- Fatia 1 executada: esqueleto, esquema SQLite, validador de fonte (testes primeiro), FONTES.md, DECISOES.md, README. 46 testes passando.
- Checagem de licença do Inep feita por leitura automatizada: páginas citam CC BY-ND 3.0; sem confirmação humana, sem Leia-me, sem links diretos de PDFs de provas. Decisão provisória D4: repositório guarda só metadados e links.
- Combinado: Rodrigo faz commit e push; o assistente entrega as mensagens de commit.
- Ponto de atenção: a Fatia 2 depende de baixar os PDFs (provas, gabarito e Matriz). Os links diretos das provas ainda não foram achados.

## 17/12/2026 (Fatia 2)
- Matriz baixada e lida: a ficha técnica (p. 4) permite reprodução citando a fonte. 30 habilidades de Matemática no banco.
- Links diretos de provas e gabaritos confirmados por HEAD (2023 a 2025). Enem 2023, 2º dia, caderno 5 baixado.
- Leitor de ZIP por faixas: só ~3 MB baixados do ZIP de 549 MB (ITENS_PROVA, Leia-me, dicionário).
- Importadas 44 questões de Matemática (2023). A tabela ITENS_PROVA fornece a habilidade oficial de cada uma e confirmou o gabarito (exceto a 177, anulada).
- Bug encontrado na conferência visual (não nos testes): páginas de coluna única e separadores verticais entravam nos recortes. Corrigido e coberto por teste.
- Achado sobre licença: o Leia-me 2023 não traz licença; só a Matriz tem permissão explícita. Pesquisa de licença fica para depois, autorizada pelo Rodrigo.
- Pendente do Rodrigo: preencher `config/prerequisitos_mt.yaml` (grafo de pré-requisitos, à mão) e conferir o rodapé de licença do portal do Inep.
