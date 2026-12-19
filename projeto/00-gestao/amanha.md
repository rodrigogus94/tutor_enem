# O que o Rodrigo precisa fazer amanhã (sexta, 18/12/2026)

Prazo final: **segunda, 21/12/2026**. A lista abaixo vem de [pendencias.md](pendencias.md), na ordem em que vale fazer. Marque `[x]` ao concluir. Tudo que não está aqui pode esperar ou depende de mim.

## Bloco 1: conferir que funciona (cerca de 1h30). É o que mais falta para o aceite
- [ ] **Commitar** o que está pendente (`git status`), em dois commits:
  1. `docs: pesquisa de licença das provas (CC BY-ND 3.0 do portal), regra D26, rascunho de pedido ao Inep e lista do que fazer amanhã` (arquivos: `FONTES.md`, `DECISOES.md` e a pasta `projeto/`)
  2. `feat(demo): modo sem imagens de questões e banco público sem texto de prova` (arquivos: `src/tutor/web/`, `src/tutor/search.py`, `src/tutor/demo.py`, `scripts/serve.py`, `scripts/build_demo_db.py`, `docker-compose.yml`, `README.md`, `tests/test_web.py`, `tests/test_public_db.py`)
  Os dois commits terminam com a linha `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- [ ] `python -m pytest -q` na raiz com o `.venv`: esperado **todos passando** (345 na última vez).
- [ ] **P15, abrir o app e usar** (20 a 30 min): `python scripts/serve.py --demo`, abrir http://127.0.0.1:8000 e seguir o "Roteiro para me testar" de [pendencias.md](pendencias.md) (Estudar, Plano, Provão, Redação, Buscar, Domínio). Olhe o layout em tela cheia e depois estreitando a janela até ~360 px. **Anote tudo que parecer estranho**, mesmo que pequeno.
- [ ] **P12, imagens das questões**: abra 3 imagens de cada ano em `data/images/` (2020 a 2025) e confira se cada uma tem **uma questão só e completa**. A questão 180 foi um erro que só apareceu olhando.
- [x] ~~Bloco 1 conferido pelo Rodrigo em 18/12 (tudo ok); melhorias visuais feitas no mesmo dia (ver diário). Se quiser repetir a conferência visual depois das melhorias, abra o app de novo.~~
- [x] ~~P26, site de aulas: 42 vídeos revisados e aprovados pelo Rodrigo (18/12). Falta só, se quiser, anotar a duração de cada um.~~
- [ ] **P31, vídeos novos do site** (30 vídeos de 15 assuntos, ver `site/testes/revisao-videos.md`): assistir, aprovar ou pedir troca, e dar uma lida nos textos de apoio.
- [ ] **P33, IA do site:** defina `DEEPSEEK_API_KEY` no seu ambiente (nunca no chat), rode `python scripts/build_ai_index.py`, deixe `site\iniciar-ia.cmd` aberto e teste o chat numa aula. Depois faça 15 perguntas e anote as respostas ruins (P32).
- [ ] **P35, hospedagem `tutor-enem`**: siga [deploy/README.md](../../deploy/README.md) (chave do Tailscale em `deploy/.env`, nunca no chat; `docker compose -f deploy/docker-compose.yml up -d --build`). Depois abra `https://tutor-enem.<sua-rede>.ts.net` e me diga o que apareceu.
- [ ] **P16, Docker** (15 min): abra o Docker Desktop e rode `docker compose up --build`; abra http://127.0.0.1:8000 e depois `docker compose down`. Se der erro, copie a mensagem para mim.

## Bloco 2: decisões (cerca de 30 min). Eu não consigo decidir por você
- [ ] **P4, licença do código**: MIT, Apache-2.0 ou GPL? (Para um projeto de portfólio, MIT ou Apache-2.0 são as escolhas comuns.) Me diga e eu coloco o arquivo `LICENSE` e a linha no README.
- [ ] **P3 e P25, licença das provas**: leia a seção 5 de [pesquisa-licenca.md](../08-relatorios/pesquisa-licenca.md) e escolha a opção da demo (A confirmar com o Inep, B sem imagens, C, D). **Realisticamente o Inep não responde até segunda**, então a demo de segunda provavelmente será a opção B, **que eu já deixei pronta** (`DEMO_NO_IMAGES=1`, ver `demo-hospedada.md`); teste-a amanhã com `python scripts/build_demo_db.py` e `DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py`. Se quiser tentar a A, revise e envie o [pedido](../08-relatorios/pedido-autorizacao-inep.md) amanhã mesmo (você confere o canal oficial).
- [ ] **P5, onde hospedar a demo** (na hospedagem, defina `TUTOR_ALLOWED_HOSTS` com o endereço público; sem isso a API responde 400, D28): escolha uma (Render parece o mais simples para Docker, mas confira o plano gratuito na página oficial). Sem decidir, a demo fica só no repositório e no vídeo.
- [ ] **P9, hora de entrega na segunda**: me diga, para eu planejar o sábado, o domingo e a manhã de segunda.

## Bloco 3: só se sobrar tempo (opcionais, cada um independente)
- [ ] **Gravar o vídeo** (3 a 5 min, [roteiro](../08-relatorios/roteiro-demonstracao.md)): só depois de o Bloco 1 passar. Se a demo for a opção B, o vídeo não pode mostrar imagens de questões.
- [ ] **P14, curar vídeos**: assistir ao trecho, anotar minutos e licença em `config/videos_mt.yaml` (cerca de 15 min por vídeo). Sem isso o catálogo fica vazio, e está tudo bem.
- [ ] **P1, pré-requisitos**: preencher `config/prerequisitos_mt.yaml` à mão (30 habilidades). Você já decidiu deixar para depois; só faça se quiser a progressão por pré-requisitos na demo.
- [ ] **P17, P21, P22 (IA)**: só se quiser a correção de redação ou as explicações geradas com IA. Exige chave de API, escolher modelo e redações com nota oficial. Pode ficar de fora; o relatório já diz que não foi executado.
- [ ] **P13, P20, P23**: conferir as premissas da agenda, da prontidão do provão e da estimativa de linhas da redação. Um olhar basta.

## Bloco 4: encerrar (fim do dia ou sábado)
- [ ] **Aceitar a Fase 7**: [verificacao.md](../07-qualidade/verificacao.md), seção 8.
- [ ] **Aprovar o relatório final (Fase 8)**: [relatorio-final.md](../08-relatorios/relatorio-final.md), seção 10, depois de ler. Se algo estiver errado ou exagerado, me diga.
- [ ] **Me mandar a lista do que você achou estranho** nos testes dos blocos 1 e 3. Com isso eu corrijo no sábado.

## Plano para o fim de semana
| Dia | Você | Eu |
|---|---|---|
| **Sexta 18/12** | Blocos 1 e 2 (mínimo) | Corrijo o que você reportar; seguimos com o que faltar |
| **Sábado 19/12** | Decisões restantes; publicar a demo (se escolheu hospedagem); ensaiar o vídeo | Ajusto a demo à sua escolha; reviso a documentação final |
| **Domingo 20/12** | Gravar o vídeo; revisar o README; fazer os últimos commits e o push | Só correções |
| **Segunda 21/12 (manhã)** | Conferir links, repositório e vídeo; entregar | Disponível para ajustes |

## O que NÃO precisa fazer amanhã
Revisar explicações geradas (não existem ainda), validar provedor de redação, ler manuais dos corretores (não serão usados, D24), preencher pré-requisitos, nota TRI, outras áreas do conhecimento.
