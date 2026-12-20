# Hospedar o Tutor Enem num servidor Linux, com o endereço `tutor-enem`

Três contêineres Linux, com um comando só:

| Contêiner | O que faz |
|---|---|
| `ts` (Tailscale) | entra na sua rede com o nome **tutor-enem** e entrega o HTTPS: o endereço fica `https://tutor-enem.<sua-rede>.ts.net`, sem número de porta |
| `site` | o site de aulas (PHP) com o banco SQLite num volume |
| `ia` | o orquestrador de IA (Python): roteador, RAG por assunto, respostas salvas e o DeepSeek |

O serviço de IA **não** é publicado: só o contêiner do site fala com ele. O segredo entre os dois, a chave do DeepSeek e a chave do Tailscale ficam só em `deploy/.env`, que o Git ignora e que nunca entra numa imagem.

## O jeito rápido no Windows (D42)

Na pasta do projeto, um clique ou um comando sobe, confere e para tudo:

| Atalho | O que faz |
|---|---|
| `iniciar-tudo.cmd` | abre o Docker Desktop se estiver fechado, sobe os três contêineres (Tailscale, site, IA), espera ficarem saudáveis e mostra o endereço `https://tutor-enem.<rede>.ts.net`; também liga o sistema local (IA, site de aulas e app de questões, em portas livres, ligados entre si) |
| `iniciar-tudo.cmd docker` / `local` | só os contêineres, ou só o sistema local |
| `iniciar-tudo.cmd docker -Reconstruir` | refaz as imagens depois de mudar o código |
| `situacao.cmd` | o que está no ar, a saúde dos contêineres, o estado do Tailscale e se cada endereço responde |
| `parar-tudo.cmd` | para tudo (os dados ficam nos volumes; subir de novo continua do mesmo ponto) |
| `iniciar-automatico.cmd` | os contêineres sobem sozinhos quando você entra no Windows (`-Remover` desfaz) |

É o `tutor.ps1` por baixo (`.	utor.ps1 iniciar|parar|situacao|logs|automatico`). Ele cria `deploy/.env` com um segredo novo se o arquivo não existir, avisa (sem mostrar valores) o que falta e, se o Tailscale pedir autorização, mostra o link para você autorizar. **Só para processos que ele mesmo iniciou** (guardados em `data/run`); nunca por nome. Lembre: com o computador desligado ou o Docker Desktop fechado, o link `tutor-enem` fica fora do ar; o `iniciar-automatico.cmd` reduz isso.

## Onde a "máquina Linux" roda

Eu não consigo criar um servidor na nuvem por você (precisaria da sua conta e de um cartão). O pacote roda igual em qualquer Linux com Docker:

1. **No seu Windows, hoje**: o Docker Desktop já está instalado (ele usa o Linux do WSL2). Serve para testar e para o período de avaliação, **mas o link só funciona com o computador ligado**.
2. **No `fornexia-srv`**, o Linux que já aparece na sua rede do Tailscale (estava desligado há 30 dias na última vez que olhei). Instale o Docker nele, clone o projeto e rode os mesmos comandos.
3. **Num servidor virtual (VPS)**, se quiser o link no ar 24 horas. Qualquer Linux pequeno (1 GB de memória) serve. O mesmo `docker compose up -d`.

## Passo a passo

**1. Pré-requisitos no Tailscale** (painel `https://login.tailscale.com/admin`)
- Em **DNS**: MagicDNS ligado e **HTTPS Certificates** ligado (você já fez isso para o Funnel).
- Em **Settings > Keys > Generate auth key**: Reusable **desligado**, Ephemeral **desligado**, sem tags, validade de 90 dias. Copie a chave (`tskey-auth-...`). **Não a cole no chat.**

**2. Configurar**
```bash
cp deploy/.env.example deploy/.env
```
Abra `deploy/.env` e preencha: `TS_AUTHKEY`, `TUTOR_AI_TOKEN` (gere com `openssl rand -hex 24` ou `python -c "import secrets;print(secrets.token_hex(24))"`) e, se quiser o chat com IA, `DEEPSEEK_API_KEY`. Para entrar com o Google, preencha as três variáveis `TUTOR_GOOGLE_*` e cadastre no Google Cloud, em "URIs de redirecionamento autorizados", `https://tutor-enem.<sua-rede>.ts.net/google-callback.php`.

**2b. Questões do Enem no site (D47)** — antes de construir a imagem, rode no computador `python scripts/export_site_questoes.py`: gera `site/database/questoes.json` e as imagens em `site/public/assets/questoes/` (~55 MB), que entram na imagem do site. Sem isso a imagem sobe normalmente, só sem a prática de questões. Ao subir, o contêiner carrega as questões sozinho (idempotente, não apaga respostas).

**3. Subir**
```bash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml logs site | grep -A3 "senha"
```
O segundo comando mostra a senha do administrador, **uma única vez** (e-mail em `TUTOR_ADMIN_EMAIL`).

**4. Abrir**: `https://tutor-enem.<sua-rede>.ts.net` (o nome da sua rede aparece em `tailscale status`). O primeiro acesso pode levar alguns segundos, porque o Tailscale emite o certificado HTTPS.

## Público ou só seu

- `TUTOR_ACESSO=publico` (padrão): qualquer pessoa com o link abre, pela internet (Funnel). Use para os testadores.
- `TUTOR_ACESSO=publico-ia`: como `publico`, e mais o caminho `/ai/` do serviço de IA (protegido pelo token), para o site numa hospedagem compartilhada usar a sua IA; ver [HOSPEDAGEM-COMPARTILHADA.md](HOSPEDAGEM-COMPARTILHADA.md), passo 11.
- `TUTOR_ACESSO=privado`: só os seus dispositivos na rede do Tailscale abrem.

Troque no `.env` e rode de novo `docker compose -f deploy/docker-compose.yml up -d`.

## No dia a dia

```bash
docker compose -f deploy/docker-compose.yml ps                  # estado (healthy = saudável)
docker compose -f deploy/docker-compose.yml logs -f ia          # ver o que o serviço de IA está fazendo
git pull && docker compose -f deploy/docker-compose.yml up -d --build   # atualizar o conteúdo/código (o banco e o progresso ficam)
docker compose -f deploy/docker-compose.yml down                # parar (os volumes ficam)
```
Para checar o site neste computador, sem passar pelo Tailscale: `http://127.0.0.1:8081` (use `TUTOR_FORCAR_HTTPS=0` no `.env` só para esse teste).

**Cópia de segurança do banco** (contas e progresso):
```bash
docker run --rm -v tutor-enem_site-data:/dados -v "$PWD":/copia alpine tar czf /copia/tutor-enem-banco.tgz -C /dados .
```

## O que ficou de fora, com franqueza
- O site roda no servidor embutido do PHP (4 processos), bom para dezenas de pessoas. Para muito mais acesso, o passo seguinte é Nginx com PHP-FPM.
- O banco é SQLite: simples e suficiente para o teste; para uso grande, o esquema MySQL existe, mas nunca foi executado de verdade.
- O contêiner do Tailscale **não foi testado com uma chave real** (não tenho a sua); testei os contêineres do site e da IA de ponta a ponta no Docker, e conferi que a imagem do Tailscale reconhece todas as variáveis usadas.
- Sem `DEEPSEEK_API_KEY`, o chat responde só com trechos das fontes.
- `ia-data` guarda as respostas salvas; se apagar o volume, a IA só perde o cache (ele se refaz).
