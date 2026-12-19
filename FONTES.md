# Fontes e licenças

Regra do projeto: **sem fonte, não entra**. Este arquivo lista cada fonte, o que foi verificado, o que não foi, e o que ainda está em aberto (TODO). Nada aqui foi inventado: onde não houve confirmação, está escrito.

Legenda: **[lido]** = li o texto no próprio documento; **[resumo]** = veio de leitura automatizada com resumo, não conferido palavra por palavra; **[HEAD]** = confirmado por requisição ao servidor.

Última atualização: 17/12/2026.

## 1. Arquivos baixados (ficam em `data/raw/`, fora do Git)

| Arquivo | Origem | sha256 |
|---|---|---|
| Matriz de Referência (58 pp., "Publicada on-line em abril de 2026") | https://download.inep.gov.br/enem/outros_documentos/enem_matriz_de_referencia_v1.pdf | `4f540d5439df00f88e13363ecaff3d884b83d16c1ae6cedbe5c2c3aabbf288b6` |
| Enem 2023, 2º dia, caderno 5 (Amarelo): prova | https://download.inep.gov.br/enem/provas_e_gabaritos/2023_PV_impresso_D2_CD5.pdf | `818b89dec87eb0b77bf77f96d3e744502c7bdffb57166d2b5137beb3a6b9ac59` |
| Enem 2023, 2º dia, caderno 5 (Amarelo): gabarito | https://download.inep.gov.br/enem/provas_e_gabaritos/2023_GB_impresso_D2_CD5.pdf | `597ab9fab55c19351f1ac98d9d722ddbae6789943d9ae8da34e7776c28f532a4` |
| Microdados 2023: `ITENS_PROVA_2023.csv` | dentro de https://download.inep.gov.br/microdados/microdados_enem_2023.zip | `27b19a80c78071a3ef49b87aa3b89b17cfbeffcf1fa4f1899913d36a54652468` |
| Microdados 2023: `Leia_Me_Enem_2023.pdf` | idem | `d2e0c39ba2223562b3bdc41f1d14ff77ad5c5d45018e9afb1a109103be14938b` |
| Microdados 2023: `Dicionário_Microdados_Enem_2023.xlsx` | idem | `1411ad89784f7f960dc1c1fc13b0d22eee696e2613cb762072665fa547ae6cf6` |

Tudo foi baixado por `scripts/fetch_inep.py` (e a Matriz com `curl`), com acesso em **17/12/2026**. O ZIP dos microdados 2023 tem 549.511.687 bytes e aceita leitura parcial (HTTP 206); o script lê só o índice e extrai os arquivos pequenos (cerca de 3 MB trafegados). O arquivo de resultados dos participantes (1,7 GB) **não foi baixado**.

### Links diretos de provas e gabaritos [HEAD]
Padrão confirmado com requisições HEAD (HTTP 200, `application/pdf`):
`https://download.inep.gov.br/enem/provas_e_gabaritos/{ANO}_{PV|GB}_impresso_D{1|2}_CD{n}.pdf`
Testados e existentes para **2023, 2024 e 2025**: `D1_CD1` e `D2_CD5`, `CD6`, `CD7` (prova e gabarito). Não testei outras cores nem os demais anos. As abas da página oficial não carregam em leitura automática, então o padrão veio de teste direto.


### Anos adicionais baixados (17/12/2026), Dia 2, caderno 5, com `scripts/fetch_inep.py`
Padrão de link confirmado por HEAD para **2020 a 2025** (cadernos `CD5`, `CD6`, `CD7`, `CD8`, `CD11`, `CD12`). Os anos de **2017 a 2019 não seguem esse padrão de nome** e não foram baixados (não adivinhei URLs).

| Ano | Prova (sha256) | Gabarito (sha256) | ITENS_PROVA (sha256) |
|---|---|---|---|
| 2020 | `854495fd40b9bd61b7280f7df87b7154dadb4e2ab705f12a3c757579f369c12b` | `5ea5529addb8ee52ac6fb4b6cafea5c54b8c2e9d00a5376f4cbdfb7e3181ef56` | `57c9eea2a56d45271d036da38f1219bdedf4a6295a9b6829690fe6b8db96444b` |
| 2021 | `508fc9db2d39df289b8a399044516af78bda3793fd398eed39c7ab0f2a393c48` | `311dbfdbf95a23578a6b23b986dddda90d50e2e9f8545a225696587b989bb873` | `94b1dedbe1b32cab244dcf8b7dee13a8a4c651e0edb45ca6f2d3178297efef1f` |
| 2022 | `068a960ff3fde64d89484995f1a323676c354ad1efa27c109f09a4bb90619756` | `2aca83d7cf5e990f63318a525883d2e77ba2d2baf815566efb96287dbf631b11` | `58c274f15013094f950ac813fe61c29ea68a557e48e013e45ba2b3abec629400` |
| 2024 | `ec4e704ab4017762ffb1eba84c55285a429d3d02ed0e58258c1171315cb34937` | `342edd1d18c0266812b9e379c7b9b2ebfcdd739857445bd03cf3c55951861297` | `6d8e293d1bd59f495feff9deee4aaa9b64fe82fd38a0169e4a06e81e1ade31de` |
| 2025 | `0a59697676989b55e6f3e40636fad164c1c26868ddba37d04e4fffc101168298` | `4feea3658a94e20fa226028824b22538cb1b7e405a6a6e547d6a7131e5c97c22` | `16688912785563f418773a5c99e562f4b43a95cac79357622f05b3d47c7a35d0` |

Os Leia-me de 2020 a 2025 foram lidos na busca de avisos de licença (nenhum traz) e os seis dicionários de dados confirmam os símbolos das respostas. Questões anuladas ficam fora do banco: 2020 (141), 2021 (178), 2022 (175), 2023 (177), 2025 (178); 2024 não teve anulada no gabarito.

### Dia 1 (Linguagens e Ciências Humanas), caderno 2 (Amarelo), 2020 a 2025, baixados em 19/12/2026 com `scripts/fetch_inep.py --dia1-caderno CD2` (D41)
Mesmo endereço e mesmo formato do Dia 2: `https://download.inep.gov.br/enem/provas_e_gabaritos/<ano>_<PV|GB>_impresso_D1_CD2.pdf`. O caderno de cada ano foi identificado comparando o gabarito do PDF com o da tabela ITENS_PROVA (a importação para se divergir). Licença: a mesma situação dos demais PDFs do Inep, **a confirmar** (D4, D26).

| Arquivo | sha256 |
|---|---|
| 2020_PV_impresso_D1_CD2.pdf | `bb69dd1d19c3645bdf7839a5836508315ebd81dca150c01bed4aa88a87a3e339` |
| 2020_GB_impresso_D1_CD2.pdf | `7cdd9420c244c164bf633c799fce2c14d2bda58ddda106fa3ff50dba9efd493f` |
| 2021_PV_impresso_D1_CD2.pdf | `993852865670a743fba7af3b5631f45a6ffb424d97105e9f5c073c95ea75c0fa` |
| 2021_GB_impresso_D1_CD2.pdf | `e6d03f7f0634cdbe96aa2e64e33298f52e4ca76a7bae409fd49920636b539c06` |
| 2022_PV_impresso_D1_CD2.pdf | `a999768280002d07bdff5a734c50645a6984edff92063dab29a7bd35c30b44f5` |
| 2022_GB_impresso_D1_CD2.pdf | `f5a5658e4ad7df49b4ac23607da21e4f6a6e36d37bb12acf45e136d9dfd17b9d` |
| 2023_PV_impresso_D1_CD2.pdf | `c1d84e5482b28caee77445c28a5b1e1aec0e637dea0240c159470315b95951b1` |
| 2023_GB_impresso_D1_CD2.pdf | `65a42155caf0473bc1f181e4ca3c3637c2d6f4a812cfb8fcddfa63fa9c784828` |
| 2024_PV_impresso_D1_CD2.pdf | `e37573f6c0a0254f972c40951bdbeabd2491957516cf77527da767df27aadaf1` |
| 2024_GB_impresso_D1_CD2.pdf | `e1198aa21e9f04e81ceb314848bab39189fd314b27e2b8dac70a7a662defeb1d` |
| 2025_PV_impresso_D1_CD2.pdf | `b1e742107beeb264a8c9d457da823d74c9d7169873ecb3d4caaf1db03fd81c3f` |
| 2025_GB_impresso_D1_CD2.pdf | `10a6daeb38ea518d8428dac0d68820ab1f3062dd4216ca6915a78ce830a2abac` |

### Edital do Enem 2023 [lido]
`Edital_Enem_2023_Impresso.pdf`, extraído do ZIP dos microdados 2023 (leitura parcial, ~2 MB trafegados), sha256 `ea94b7f7d1050b6c119b98badc2c42c026f7cc72d158becd070e5f337f1d13b5`, acesso em 17/12/2026. O que foi usado (conferido no texto):
- **Item 3.2:** quatro provas objetivas de 45 questões e uma redação.
- **Item 3.4:** 1º dia (Linguagens e Redação + Ciências Humanas): 5 h 30 min.
- **Item 3.5:** 2º dia (Ciências da Natureza + **Matemática**): **5 h**, contadas a partir da autorização do chefe de sala.
- **Item 1.7:** portões abrem 12h e fecham 13h; provas começam às 13h30; terminam 19h (1º dia) e 18h30 (2º dia).
- **Itens 11.1.35 e 11.1.34:** não sair em definitivo antes de 2 h do início; quem sai nos últimos 30 min não leva o cartão-resposta.
Derivado por mim (não está no Edital): o tempo do provão de Matemática = 300 min ÷ 90 questões × nº de questões (150 min para 45).
Licença do Edital: não verificada (documento de publicação oficial no DOU).

### Formatos das APIs de provedores (consultados em 17/12/2026)
Resumo fornecido por agente de leitura das páginas oficiais; partes das páginas foram resumidas, não lidas inteiras:
- **OpenAI Chat Completions** (https://developers.openai.com/api/reference/resources/chat): `POST /chat/completions`, `model` e `messages` obrigatórios, texto em `choices[0].message.content` [lido]. Host completo e cabeçalho `Authorization: Bearer` [resumo].
- **DeepSeek** (https://api-docs.deepseek.com/): `POST https://api.deepseek.com/chat/completions`, `Authorization: Bearer`, mesmo corpo e resposta da OpenAI [lido]. Atenção: se `thinking` e `reasoning_effort` forem omitidos, o modo de raciocínio fica ligado por padrão.
- **Anthropic Messages** (https://platform.claude.com/docs/en/api/messages): `POST /v1/messages`, `model`, `max_tokens` e `messages` [lido]; `x-api-key`, `anthropic-version: 2023-06-01`, host `api.anthropic.com` e `content[0].text` na resposta [resumo, **não conferidos**].
- **Ollama** (https://github.com/ollama/ollama/blob/main/docs/api.md): `POST http://localhost:11434/api/chat`, `model` obrigatório, `stream: false`, texto em `message.content` [lido]. A documentação está migrando para docs.ollama.com.
Nenhum nome de modelo está no código: `config/provedores.yaml` vem com `modelo` vazio.

### Vídeos e fontes didáticas (A3, parcial)
Busca em 17/12/2026: **nenhuma licença publicada** foi encontrada para os vídeos da UNIVESP e da TV Escola no YouTube; o texto do ProEdu/MEC cita CC BY-SA como padrão para os materiais dele, não para a TV Escola. Candidato anotado (não carregado): "Matemática Básica - Porcentagem - Parte 1", canal UNIVESP, https://www.youtube.com/watch?v=aM0WcERZZ44 (título e canal confirmados pelo oEmbed do YouTube; duração, licença e assunto **não** confirmados).

### Videoaulas do site (`config/site_conteudo.yaml`, 18/12/2026)
42 vídeos do YouTube, de cerca de 30 canais diferentes (o que mais aparece é o Brasil Escola Oficial, com 7), escolhidos por busca para cada assunto. Para cada um, a consulta pública **oEmbed do YouTube** (`https://www.youtube.com/oembed?url=...`) respondeu 200, ou seja, o vídeo existe e permite incorporação; dela vieram o canal e o título real, gravados em `canal` e `titulo_video`. Dois candidatos foram descartados (404 e 403).
**Revisão:** em 18/12/2026 o Rodrigo assistiu aos 42 vídeos e confirmou que tratam do assunto em que estão (`revisada: true`, `revisado_por: Rodrigo`). **Não foi confirmado:** revisão por um professor, a duração, a licença do vídeo (**sem licença de reuso conhecida**: o site só incorpora o player oficial, não copia nem baixa nada) e a atualidade para a prova. A aula mostra o chip "Revisada". A ligação de cada assunto com habilidades da Matriz é uma sugestão (o texto das habilidades é o da Matriz, com a fonte e a licença da seção 1).

### Redação (documentos do Inep, baixados em 17/12/2026 para `data/raw/redacao/`, fora do Git)
| Arquivo | Origem | sha256 |
|---|---|---|
| Cartilha do Participante: A Redação do Enem 2022 (**lida**; usada) | https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf | `b57677e13ef4ec28b03a147de0b24f33b63873cc13fc2795c71507a654a1588b` |
| Manual da Competência 1 (78 pp.) | https://download.inep.gov.br/educacao_basica/enem/downloads/2020/Competencia_1.pdf | `3e7f30eae71bab5fa8b3716d51c7b6b94d5855b8eb4bf072367766d1943bea5b` |
| Manual da Competência 2 | idem, `Competencia_2.pdf` | `62b9d4f3b766455d04c4f2032703c7094bf63a1f2ff99222429635e920c90e5c` |
| Manual da Competência 3 | idem, `Competencia_3.pdf` | `d8af8f30f1141aee5b3b9fc380bad2b953993a74992575df2776749dad2399c6` |
| Manual da Competência 4 | idem, `Competencia_4.pdf` | `83281f7ebab10f7f00c1f5cbaf9d14ff7b47e8c208b1597b81befe443c5bba55` |
| Manual da Competência 5 | idem, `Competencia_5.pdf` | `362b401f8628716c38bf0d282b926441a1968da03df1ec4cb512750f5b54742e` |
| Situações de nota zero (125 pp.) | idem, `Situacoes_nota_zero.pdf` | `b3de1934c2182f34e9a8a625663ee27065c89ea936b6e5cfc9abdd94d063e2b0` |

- **Licença da Cartilha [lido]:** "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte." (ficha técnica, p. 4 do PDF). Por isso `config/redacao_criterios.yaml` reproduz, sem alteração, os níveis das cinco competências (p. 13 a 25 do PDF) e vai para o repositório.
- **Regras usadas, conferidas no texto da Cartilha:** nota de 0 a 200 por competência, total 1.000, média dos dois avaliadores; discrepância = diferença de mais de 100 pontos no total ou mais de 80 em uma competência (terceiro avaliador); nota zero para texto de até 7 linhas manuscritas e para cópia sem pelo menos 8 linhas de produção própria; linhas com cópia, inteiras ou em parte, não contam. A Cartilha **não** diz quantas linhas a folha tem: o app não afirma um máximo.
- **Manuais das competências e "situações de nota zero": lidos só até achar a restrição, e NÃO USADOS.** A página 2 de **cada um dos seis** traz (Módulo de capacitação da Fundação Getulio Vargas, para corretores): "O conteúdo presente neste material é sigiloso e não pode ser divulgado, distribuído, impresso ou utilizado para qualquer outra finalidade que não faça parte do objetivo específico do curso de capacitação". Nenhum trecho deles está no repositório, no banco, nos prompts nem na interface (`tests/test_repo_hygiene.py` impede referência a eles). O prompt previa usá-los como base das leituras por IA; isso ficou de fora (D24). Os PDFs continuam em `data/raw/redacao/` (fora do Git); pode apagá-los.
- **Orientações da Cartilha usadas no lugar deles:** `config/redacao_orientacoes.yaml` (gerado de `scripts/import_redacao_criterios.py`) guarda, sem alteração, o texto explicativo de cada competência (seções 1.1 a 1.5, p. 13 a 25 do PDF), as 12 razões de nota zero (p. 8) e as frases das regras que o código aplica (tangenciamento, p. 17; fuga ao tema e tipo textual, p. 18; linhas com cópia, p. 9). Mesma licença da Cartilha.
- **Redações comentadas da Cartilha:** são todas **nota 1.000** (amostra do Enem 2021) e trazem o nome dos participantes. Não foram copiadas para o repositório. Servem só como teto; para validar um provedor é preciso também redações com notas oficiais mais baixas, que ainda não tenho (P22).

### Resultados dos participantes: taxa de acerto e distribuição das alternativas (A1)
Lidos **em fluxo**, direto do ZIP remoto de cada ano (HTTP Range), por `scripts/fetch_results.py`. O arquivo de resultados (1,4 a 2,0 GB) **não foi salvo**: só os totais por prova e questão ficam em `data/raw/resultados_ANO.json` (sem dado de participante). Baixados ~0,4 GB por ano (~2,5 GB no total), acesso em 17/12/2026.

| Ano | Arquivo lido no ZIP | Linhas | Participantes da prova importada | sha256 do resumo |
|---|---|---|---|---|
| 2020 | `MICRODADOS_ENEM_2020.csv` | 5.783.109 | 625.032 (prova 588) | `101b4b75ea52ca9447e1479a7f29d4c25eba744bb6b8a86ecc25aa403d09bc7d` |
| 2021 | `MICRODADOS_ENEM_2021.csv` | 3.389.832 | 540.520 (prova 900) | `a5929e7a4dd263b75ea69c54bf452d5fd15b3f1e6e6a1c5d539de146442ad3ad` |
| 2022 | `MICRODADOS_ENEM_2022.csv` | 3.476.105 | 578.696 (prova 1076) | `762ba8a2cb486780f06a930f3e079a2ce970fc1c92024cb1f1353db5b12f318b` |
| 2023 | `MICRODADOS_ENEM_2023.csv` | 3.933.955 | 668.909 (prova 1212) | `46e675f693559c1600a4acc49d7fad3ea34a405fa8b1f780aa397a1f6fa6e147` |
| 2024 | `RESULTADOS_2024.csv` | 4.332.944 | 747.639 (prova 1408) | `bcf51a83d57bd96721770a5492ffffe8c2a9c874b5a020ef4b14e90056619665` |
| 2025 | `RESULTADOS_2025.csv` (Deflate64) | 4.810.772 | 794.416 (prova 1472) | `6a24654770ba7d04e6af13d15bec69f94e17d0ed0a9912afe056ddff17bc5c75` |

- **Símbolos [lido nos dicionários de 2020 a 2025]:** `A` a `E`; `*` = dupla marcação; `.` = em branco; `TP_PRESENCA_MT = 1` = presente (os seis dicionários trazem o mesmo texto).
- **Definições:** participante = presente que fez a prova importada (CO_PROVA_MT; as versões adaptadas e a reaplicação ficam de fora); taxa de acerto = acertos ÷ participantes (em branco e dupla marcação contam como erro); "em branco" no banco = em branco + dupla marcação.
- **Conferência de alinhamento:** a importação para se o gabarito do CSV divergir do banco; e a correlação de Spearman entre a dificuldade oficial `b` e a taxa de acerto é **-0,785** nas 265 questões (`eval/results/avaliacao-sistema.md`).
- **Licença:** como as provas, "A CONFIRMAR" (o Leia-me não traz licença); só totais agregados foram gravados, mas o dado de origem é do Inep.

### Páginas oficiais consultadas
| Página | URL | Situação |
|---|---|---|
| Provas e gabaritos | https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos | Abas não carregaram [resumo] |
| Outros documentos | https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/outros-documentos | Lida [resumo] |
| Microdados do Enem | https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem | Lida [resumo] |
| Termo de Uso e Aviso de Privacidade | https://www.gov.br/pt-br/termos-de-uso | Lida [resumo]; atualizada em 10/11/2025 |

Links citados pelas páginas e ainda não usados: manuais de correção da redação (2020) `https://download.inep.gov.br/educacao_basica/enem/downloads/2020/Competencia_1.pdf` a `Competencia_5.pdf` e `Situacoes_nota_zero.pdf`; cartilha do participante (PDF mais recente encontrado, 2022) `https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf`.

## 2. Licença: o que se sabe (T004)

| Material | O que diz | Fonte da informação |
|---|---|---|
| **Matriz de Referência** | "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte." | **[lido]** ficha técnica do PDF, p. 4 |
| Páginas do portal (provas e gabaritos, Enem, microdados, dados abertos) | "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada." Link do rodapé: `https://creativecommons.org/licenses/by-nd/3.0/deed.pt_BR` | **[lido]** no HTML das 4 páginas, 17/12/2026 (antes só em resumo) |
| **Provas e gabaritos (PDFs)** | Nenhum dos 6 cadernos de 2020 a 2025 nem dos 6 gabaritos traz aviso de direitos ou de licença. A frase do portal é sobre "este site"; **não está dito** que cobre os PDFs de `download.inep.gov.br`. As questões contêm textos e imagens de terceiros (créditos no próprio caderno) | **[lido]** (ausência de aviso); aplicação da licença aos PDFs: **desconhecida** |
| **Microdados (Leia-me 2020 a 2025)** | Nenhum Leia-me menciona licença, direitos nem redistribuição | **[lido]** |

**Ressalvas**
- ~~A frase CC BY-ND 3.0 precisa ser conferida~~ **Conferida em 17/12/2026** no HTML das páginas (ver tabela acima).
- "Sem Derivações" costuma significar: pode compartilhar **sem modificar**, com atribuição. Recortar, converter em imagem ou extrair texto de uma prova pode ser considerado adaptação. Esta nota não é parecer jurídico.
- O `Edital_Enem_2023_Impresso.pdf` e os outros documentos técnicos dentro do ZIP não foram lidos.

**Decisão provisória (DECISOES.md, D4):** o repositório público guarda **só metadados, links e scripts**. Os PDFs, as imagens das questões e o banco com os textos ficam em `data/` (ignorado pelo Git). O texto das habilidades da Matriz pode ser reproduzido (citando a fonte), porque a licença da Matriz permite.

**Pesquisa de licença feita em 17/12/2026:** ver `projeto/08-relatorios/pesquisa-licenca.md` (fontes, citações, riscos por uso e opções) e o rascunho de pedido ao Inep em `projeto/08-relatorios/pedido-autorizacao-inep.md`. Falta a decisão do Rodrigo (P3). Cada registro de questão no banco continua marcado com "A CONFIRMAR" no campo de licença.

## 3. O que o Leia-me e as tabelas de 2023 informam [lido]

- A base `ITENS_PROVA_2023` traz, "para cada tipo de prova", a posição do item, a **habilidade**, a cor da prova, a área, o gabarito e **os parâmetros psicométricos dos itens**. Ou seja, em 2023 há parâmetros TRI (`NU_PARAM_A/B/C`), e não só em 2020 como o prompt supunha. A nota TRI do Inep continua não reprodutível; qualquer estimativa será rotulada como estimativa.
- O mapeamento questão → habilidade vem **desta tabela oficial** (`CO_HABILIDADE`), não de inferência nossa.
- Caderno 5 (Amarelo), Matemática = `CO_PROVA` 1212, posições 136 a 180. O gabarito do PDF coincide com o da tabela em 44 de 45 questões; a diferença é a **questão 177**, anulada no PDF e marcada na tabela como "Exclusão pedagógica" (ela fica fora do banco). O item da posição 170 foi abandonado na calibração ("Bis<0,01 e Problemas na convergência"): tem gabarito (D) mas não tem parâmetros.

## 4. Fontes candidatas para conteúdo didático (NÃO verificadas)

MEC RED (recursos educacionais abertos), livros do PNLD, vídeos de canais públicos (TV Escola, Univesp).
TODO: verificar link e licença de cada item antes de usar. Nenhum item delas está no banco.

## 5. Pendências abertas

- [x] Rodapé de licença do portal conferido (CC BY-ND 3.0); ficha técnica dos PDFs de prova: não há aviso nenhum.
- [~] **Pesquisa de licença** feita (`pesquisa-licenca.md`); falta confirmar com o Inep se a licença cobre os PDFs e recortes de questões.
- [x] Ler os Leia-me de 2020 a 2022, 2024 e 2025 (sem aviso de licença) e conferir os dicionários.
- [x] Ler o `Edital_Enem_2023_Impresso.pdf` (durações e regras do dia de prova, para o provão) — feito em 17/12/2026, ver seção acima.
- [x] Taxa de acerto por questão e distribuição das alternativas (arquivo de resultados, leitura em fluxo): feito para 2020 a 2025 em 17/12/2026, ver seção abaixo.
- [ ] Licença das redações comentadas da cartilha (validação da correção por IA).
- [x] Baixar a Matriz, calcular o hash e registrá-la como fonte.
- [x] Encontrar links diretos dos PDFs de provas e gabaritos.
- [x] Ler o Leia-me dos microdados 2023.

**IA (D37), 19/12/2026.** Preços do DeepSeek: página oficial `https://api-docs.deepseek.com/quick_start/pricing`, lida em 19/12/2026 (`deepseek-flash`: entrada US$ 0,15 fora do pico e US$ 0,30 no pico, saída US$ 0,60 e US$ 1,20; `deepseek-v4-pro`: US$ 0,66 e 1,32 de entrada, US$ 1,98 e 3,96 de saída; pico de seg. a sex., 01–04h e 06–10h UTC; "o DeepSeek reserva o direito de ajustar os preços"). Buscas na internet traziam números diferentes, então vale a página. Preços do Claude: tabela da skill `claude-api`, de 03/11/2026. OAuth do OpenRouter com PKCE: documentação `https://openrouter.ai/docs/oauth` (a troca do código por chave em `/api/v1/auth/keys`); a URL de chat do OpenRouter e os modelos dele **não foram testados**. Que DeepSeek e Anthropic não oferecem login de terceiros para API: busca de 19/12/2026, fontes secundárias; confira os termos oficiais.

**Atualização de 19/12/2026 (D35):** foram acrescentados 15 assuntos com 30 vídeos de canais como Brasil Escola Oficial, Não Perca a Cabeça, Stoodi, Fique Tranquilo, Portal do Enem e outros, achados por busca e conferidos no oEmbed (existem e permitem incorporação). **Ninguém assistiu a esses 30**: ficam `revisada: false`. Cada assunto (os 21 antigos e os 15 novos) tem um **texto de apoio** em `config/site_textos/`, escrito para o projeto a partir de conhecimento geral dos conteúdos do Ensino Médio e, na Redação, das regras já adotadas da Cartilha do Participante; nenhuma fonte foi copiada e nada foi revisado por um professor.
