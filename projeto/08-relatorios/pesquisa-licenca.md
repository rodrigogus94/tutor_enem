# Pesquisa de licença das provas do Enem (P2 e P3)

**Data:** 17/12/2026 · **Versão:** 1.0 · **Autor:** Claude, a pedido do Rodrigo · **Natureza:** levantamento de fontes, **não é parecer jurídico**.

> Escrito para: o Rodrigo, que precisa decidir o que a demo pública, o vídeo e o repositório podem mostrar. A decisão final deve passar por quem entenda de direito autoral ou pelo próprio Inep.

## 1. Resumo
- **Confirmado, com texto literal:** as páginas do portal do Inep sobre o Enem e os microdados dizem que "todo o conteúdo deste site" está sob **Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada** (CC BY-ND 3.0). Isso fecha o P2.
- **Não confirmado:** que essa frase valha também para os **PDFs das provas**, hospedados em `download.inep.gov.br`. Nenhuma das 6 provas, dos 6 gabaritos e dos 6 Leia-me que abri traz aviso de direitos ou de licença.
- **A parte delicada:** "Sem Derivações" proíbe **adaptações**. Recortar uma questão da prova e mostrá-la como imagem pode ou não ser uma adaptação; o texto da licença não resolve isso. Além disso, as questões trazem textos e imagens de terceiros, cujos direitos não são do Inep.
- **O que já está seguro:** a Matriz de Referência e a Cartilha do Participante permitem reprodução citando a fonte (frase literal nos próprios PDFs). Os manuais dos corretores são sigilosos (D24).
- **Recomendação:** manter a regra atual (nada de PDFs, imagens ou banco no repositório público) e, para a demo, pedir a confirmação ao Inep antes de mostrar questões. Opções na seção 5.

## 2. O que foi verificado, e como
| # | Fonte | O que diz | Como verifiquei | Confiança |
|---|---|---|---|---|
| 1 | Portal do Inep: páginas "Provas e gabaritos", "Enem", "Microdados do Enem" e "Dados abertos" (gov.br/inep) | "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada." O link do rodapé aponta para `creativecommons.org/licenses/by-nd/3.0/deed.pt_BR` | Baixei o HTML de cada página e procurei a frase e o link no código (texto literal) | **Alta** (as 4 páginas, 17/12/2026) |
| 2 | Texto legal da CC BY-ND 3.0 (`creativecommons.org/licenses/by-nd/3.0/legalcode`) | Concede: reproduzir a obra, incluí-la em coletâneas, distribuí-la e apresentá-la publicamente, e "fazer as modificações tecnicamente necessárias para exercer os direitos em outras mídias e formatos". **Não** concede fazer adaptações. "Adaptação" inclui "any other form in which the Work may be recast, transformed, or adapted"; uma coletânea não é adaptação quando a obra entra "in its entirety in unmodified form" | Li o texto legal em inglês (original) | **Alta** (o texto), **baixa** (como aplicar ao caso) |
| 3 | PDFs de prova e gabarito de 2020 a 2025 (`download.inep.gov.br`) | Nenhum aviso de direitos ou licença; as questões citam fontes de terceiros (livros, jornais, imagens) | Procurei "direitos autorais", "licença", "Creative Commons", "reprodução" etc. em todas as páginas | **Alta** (que não há aviso); a licença desses arquivos segue **desconhecida** |
| 4 | Leia-me dos microdados 2020 a 2025 | Nenhum aviso de licença | idem | **Alta** |
| 5 | Matriz de Referência e Cartilha do Participante | "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte." | Li nos PDFs (FONTES.md) | **Alta** |
| 6 | Manuais de capacitação dos corretores (FGV) | Sigilosos: "não pode ser divulgado, distribuído, impresso ou utilizado" fora do curso | Li a página 2 de cada um (D24) | **Alta** |
| 7 | Decreto 8.777/2016 (Política de Dados Abertos) | "dados abertos": "disponibilizados sob licença aberta que permita sua livre utilização, consumo ou cruzamento, limitando-se a creditar a autoria ou a fonte" (art. 2º, III); "permissão irrestrita de reuso das bases de dados publicadas em formato aberto" (art. 3º, IV); o órgão deve "indicar o detentor de direitos autorais pertencentes a terceiros e as condições de utilização por ele autorizadas" (art. 4º, §2º) | Leitura por agente do texto do Planalto (citações do agente; não conferi no site) | **Média** |
| 8 | Termos de uso do gov.br e `dados.gov.br` | gov.br: a frase de CC BY-ND só apareceu em resumo, não conferi; `dados.gov.br/pagina/politica-de-dados-abertos`: **HTTP 401**, não consegui ler | Agentes de leitura | **Não verificado** |

## 3. O que os fatos permitem concluir (e o que não)
1. **A licença é "Sem Derivações".** Uma licença ND não é uma licença "aberta" no sentido da Open Definition citada na política de dados abertos do governo. Há, portanto, uma tensão entre o decreto (licença aberta, reuso irrestrito) e o aviso real do portal (BY-ND). Não sei como o Inep resolve isso, e não é algo que eu deva presumir.
2. **A licença do site não diz que cobre os PDFs.** A frase é "todo o conteúdo deste site". Os PDFs ficam em outro endereço (`download.inep.gov.br`) e não carregam aviso. É razoável supor que o Inep os trate igual, mas isso é suposição.
3. **Dados e fatos**: a taxa de acerto, a distribuição das alternativas e a tabela de itens são números calculados ou publicados; o risco de direito autoral sobre eles é menor do que sobre o texto das questões. Ainda assim, vieram de um arquivo do Inep sob a mesma incerteza.
4. **Terceiros**: o decreto obriga o órgão a indicar quando o direito é de terceiros. Nas provas, os créditos aparecem no próprio caderno (por exemplo, "DIXSON, A. F. Mammalian Sexuality"). Mesmo que o Inep autorize, imagens e textos de terceiros dentro de uma questão podem ter outros donos.

## 4. Cada uso do projeto, com o risco que enxergo
| Uso | Situação | Risco |
|---|---|---|
| Repositório público só com código, metadados, links e scripts que baixam os PDFs do Inep | Nada do Inep é copiado ou redistribuído | **Baixo** (já é o que está em D4) |
| Texto das habilidades da Matriz, critérios e orientações da Cartilha | Permissão expressa citando a fonte | **Baixo** |
| App rodando no computador de quem montou o banco com os próprios downloads (imagens geradas localmente) | Uso privado do usuário; o projeto não distribui o conteúdo | **Baixo a médio** (a geração do recorte é feita por quem usa) |
| Demo hospedada mostrando imagens recortadas das questões | Distribuição pública de recortes (possível "adaptação"; conteúdo de terceiros) | **Médio a alto** |
| Vídeo público mostrando questões na tela | Apresentação pública do conteúdo | **Médio** |
| Mostrar o PDF original, inteiro e sem alteração, ou só o link para o Inep | Em tese dentro do que a licença concede (se ela valer para o PDF), ou nenhuma cópia (link) | **Baixo** |
| Enviar o texto das questões a uma API de IA para gerar explicações | Cópia do texto a um terceiro | **Médio** (por isso o script exige `--confirmo-envio`) |

## 5. Opções para a demo
- **A. Pedir confirmação ao Inep** (recomendada): perguntar, pelo canal oficial, se pode exibir questões recortadas em uma demonstração educacional sem fins lucrativos, com atribuição. Rascunho do pedido em [pedido-autorizacao-inep.md](pedido-autorizacao-inep.md). Se autorizar por escrito, a demo sai com imagens.
- **B. Demo sem imagens de questões (já construída, D27):** mostra a interface, o texto das habilidades, a agenda, o plano, a busca nas habilidades e os relatórios; a questão aparece como "Enem 2023, questão 140" com **link** para a prova original no site do Inep. O fluxo de estudo perde força, mas é seguro. Eu implemento depois que você escolher.
- **C. Demo com o PDF original inteiro, sem recorte** (uma página do caderno, sem alterações, com atribuição): em tese mais perto do que a licença concede, mas o PDF teria de ser servido por mim (distribuição) e a licença dele é incerta. Não recomendo sem a confirmação do item A.
- **D. Só repositório e vídeo sem questões:** o vídeo mostra o app com a tela das questões desfocada ou com o modo B.

## 6. O que continua em aberto
- Se a CC BY-ND do site vale para os PDFs de `download.inep.gov.br` e para os microdados.
- Se um recorte de uma questão conta como "adaptação" (Sem Derivações).
- Quem detém os direitos de textos e imagens dentro das questões de Matemática.
- `dados.gov.br` e o Termo de Uso do gov.br: não consegui ler o texto original.
- Parecer de pessoa habilitada (advogado de direito autoral ou o próprio Inep).
