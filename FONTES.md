# Fontes e licenças

Regra do projeto: **sem fonte, não entra**. Este arquivo lista cada fonte, o que foi verificado, o que não foi, e o que ainda está em aberto (TODO). Nada aqui foi inventado: onde não houve confirmação, está escrito.

Última atualização: 17/12/2026.

## 1. Fontes oficiais do Inep (acessadas em 17/12/2026)

| Fonte | URL | Uso previsto | Situação |
|---|---|---|---|
| Provas e gabaritos | https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos | Questões e gabaritos | Página lida, mas as abas de conteúdo não carregaram: **links diretos dos PDFs não confirmados** |
| Matriz de Referência | https://download.inep.gov.br/enem/outros_documentos/enem_matriz_de_referencia_v1.pdf | Habilidades por área | Link indicado pelo Inep na página "Outros documentos"; PDF ainda não baixado nem conferido (hash pendente) |
| Outros documentos | https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/outros-documentos | Cartilha de redação, manuais de correção | Página lida |
| Microdados do Enem | https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem | Taxa de acerto por item, distribuição por alternativa | Página lida; ZIPs **não abertos** |

Links diretos citados pela página (via leitura automatizada, a conferir ao baixar):
- Microdados 2025: https://download.inep.gov.br/microdados/microdados_enem_2025.zip
- Microdados 2024: https://download.inep.gov.br/microdados/microdados_enem_2024.zip
- Manuais de correção da redação (2020): https://download.inep.gov.br/educacao_basica/enem/downloads/2020/Competencia_1.pdf até `Competencia_5.pdf` e `Situacoes_nota_zero.pdf`
- Cartilha do participante (PDF direto mais recente encontrado, 2022): https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf

## 2. Checagem de licença (T004)

**O que as páginas dizem.** O rodapé do conteúdo das páginas lidas traz: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada" (CC BY-ND 3.0, https://creativecommons.org/licenses/by-nd/3.0/deed.pt_BR). O Termo de Uso e Aviso de Privacidade do gov.br está em https://www.gov.br/pt-br/termos-de-uso (atualizado em 10/11/2025).

**Ressalvas importantes**
- A frase da licença foi obtida por leitura automatizada com resumo; **não foi conferida palavra por palavra por uma pessoa**. TODO (Rodrigo): abrir uma das páginas e confirmar o rodapé.
- Nenhuma página lida diz que essa licença cobre expressamente os PDFs de provas, os documentos ou os ZIPs de microdados. Nenhuma traz regra específica de redistribuição.
- O Leia-me e o dicionário de dados dos microdados **não foram lidos** (ficam dentro dos ZIPs). Ainda não sabemos se há taxa de acerto por item ou distribuição por alternativa. TODO: baixar um ZIP, ler o Leia-me e registrar aqui.
- "Sem Derivações" (ND) significa, em geral, que é permitido compartilhar o material **sem modificá-lo** e com atribuição. Texto extraído, reformatado ou recortado de uma prova pode ser considerado adaptação. Esta nota não é parecer jurídico.

**Decisão provisória (conservadora, ver DECISOES.md, D4)**
- O repositório público guarda **somente metadados e links**, mais um script que baixa os PDFs oficiais para uso local (`data/raw/`, fora do Git).
- Textos de questões só entram no repositório se a checagem acima confirmar que é permitido.
- Para a demo, avaliar o uso de um conjunto local de questões, sem publicá-lo no GitHub.

## 3. Fontes candidatas para conteúdo didático (NÃO verificadas)

MEC RED (recursos educacionais abertos), livros do PNLD, vídeos de canais públicos (TV Escola, Univesp).
TODO: verificar link e licença de cada item antes de usar. Nenhum item delas está no banco.

## 4. Pendências abertas

- [ ] Confirmar a licença (rodapé e alcance sobre PDFs e microdados).
- [ ] Encontrar e registrar os links diretos dos PDFs de provas e gabaritos (as abas não carregaram na leitura automática).
- [ ] Baixar a Matriz, calcular o hash sha256 e registrá-la como fonte.
- [ ] Ler o Leia-me dos microdados (taxa de acerto, distribuição por alternativa, parâmetros de itens).
- [ ] Durações e regras do dia de prova no edital do ano (para o provão).
- [ ] Licença das redações comentadas da cartilha (para validar a correção por IA).
