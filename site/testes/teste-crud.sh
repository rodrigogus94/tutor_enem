#!/usr/bin/env bash
# Teste de ponta a ponta do CRUD de aulas e da segurança (somente contra localhost).
#
# Uso (com o servidor já rodando contra um banco DE TESTE, nunca o real):
#   BASE=http://localhost:8001 DB=/caminho/teste.sqlite ADMIN_SENHA='...' bash testes/teste-crud.sh
#
# Precisa de: curl, php (com pdo_sqlite ligado via -d extension=pdo_sqlite -d extension=sqlite3).
set -u
BASE="${BASE:?defina BASE, ex.: http://localhost:8001}"
DB="${DB:?defina DB, caminho do banco SQLite de teste}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@tutor.local}"
ADMIN_SENHA="${ADMIN_SENHA:?defina ADMIN_SENHA}"
case "$BASE" in http://localhost:*|http://127.0.0.1:*) ;; *) echo "Recuso rodar fora de localhost."; exit 2;; esac

TMP="$(mktemp -d)"; JAR="$TMP/jar"; OUT="$TMP/out"
PHP=(php -d extension=pdo_sqlite -d extension=sqlite3)
OK=0; FALHA=0

req()  { curl -s -c "$JAR" -b "$JAR" -o "$OUT" -w "%{http_code}" "$@"; }
loc()  { curl -s -c "$JAR" -b "$JAR" -o "$OUT" -D "$TMP/h" -w "" "$@"; grep -i '^location:' "$TMP/h" | tr -d '\r' | sed 's/^[Ll]ocation: //'; }
csrf() { grep -o 'name="_csrf" value="[^"]*"' "$1" | head -1 | sed 's/.*value="//;s/"$//'; }
dbq()  { "${PHP[@]}" -r '$p=new PDO("sqlite:".$argv[1]); $s=$p->query($argv[2]); $r=$s?$s->fetchColumn():false; echo $r===false?"":$r;' "$DB" "$1"; }
limpar_jar() { : > "$JAR"; }

ok()   { OK=$((OK+1));   printf "  \033[32mOK\033[0m     %s\n" "$1"; }
falha(){ FALHA=$((FALHA+1)); printf "  \033[31mFALHOU\033[0m %s  (esperado: %s | obtido: %s)\n" "$1" "$2" "$3"; }
igual(){ if [ "$3" = "$2" ]; then ok "$1"; else falha "$1" "$2" "$3"; fi; }
contem(){ if grep -q -F -- "$2" "$OUT"; then ok "$1"; else falha "$1" "contém: $2" "não contém"; fi; }
naocontem(){ if grep -q -F -- "$2" "$OUT"; then falha "$1" "NÃO conter: $2" "contém"; else ok "$1"; fi; }

echo "== 1. Acesso sem login"
limpar_jar
igual "admin/aulas.php sem login redireciona (303)" "303" "$(req "$BASE/admin/aulas.php")"
L=$(loc "$BASE/admin/aulas.php"); case "$L" in */admin/login.php*) ok "redireciona para o login";; *) falha "redireciona para o login" "*/admin/login.php*" "$L";; esac
igual "aula-form sem login (303)" "303" "$(req "$BASE/admin/aula-form.php")"
igual "aula-excluir sem login (303)" "303" "$(req "$BASE/admin/aula-excluir.php?id=1")"
igual "sair.php por GET é recusado (405)" "405" "$(req "$BASE/admin/sair.php")"

echo "== 2. Login"
req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
[ -n "$T" ] && ok "formulário de login traz token CSRF" || falha "token CSRF no login" "token" "vazio"
igual "POST de login SEM token CSRF → 403" "403" "$(req -X POST "$BASE/admin/login.php" --data-urlencode "email=$ADMIN_EMAIL" --data-urlencode "senha=$ADMIN_SENHA")"
req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
igual "senha errada → 200 com mensagem" "200" "$(req -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=$ADMIN_EMAIL" --data-urlencode "senha=errada")"
contem "mensagem genérica de erro" "E-mail ou senha incorretos."
req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=naoexiste@teste.local" --data-urlencode "senha=qualquer" >/dev/null
contem "e-mail inexistente dá a MESMA mensagem (não revela se existe)" "E-mail ou senha incorretos."

echo "== 3. Limite de tentativas (e-mail inexistente de teste)"
for i in 1 2 3 4 5; do
  req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
  req -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=bloqueio@teste.local" --data-urlencode "senha=tentativa$i" >/dev/null
done
req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=bloqueio@teste.local" --data-urlencode "senha=outra" >/dev/null
contem "6ª tentativa é bloqueada" "Muitas tentativas"
igual "bloqueio responde 429" "429" "$(curl -s -o /dev/null -w '%{http_code}' -c "$JAR" -b "$JAR" -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=bloqueio@teste.local" --data-urlencode "senha=x")"

echo "== 4. Login correto e redirecionamento seguro"
limpar_jar
req "$BASE/admin/login.php?next=//evil.example/x" >/dev/null; T=$(csrf "$OUT")
L=$(loc -X POST "$BASE/admin/login.php?next=//evil.example/x" --data-urlencode "_csrf=$T" --data-urlencode "email=$ADMIN_EMAIL" --data-urlencode "senha=$ADMIN_SENHA")
case "$L" in *evil.example*) falha "open redirect bloqueado" "não ir para evil.example" "$L";; */admin/aulas.php) ok "login ok; destino externo (//evil.example) ignorado";; *) falha "login redireciona para aulas.php" "*/admin/aulas.php" "$L";; esac
igual "lista de aulas abre logado (200)" "200" "$(req "$BASE/admin/aulas.php")"
contem "lista mostra o título da página" "Gerenciar aulas"
contem "botão Sair presente" ">Sair</button>"

AS1=$(dbq "SELECT id FROM assuntos WHERE slug='funcao-2grau'")      # Matemática
AS2=$(dbq "SELECT id FROM assuntos WHERE slug='cinematica'")        # Ciências da Natureza
[ -n "$AS1" ] && [ -n "$AS2" ] && ok "assuntos de teste existem no banco (funcao-2grau, cinematica)" || falha "assuntos de teste" "ids" "vazio"

echo "== 5. Criar aula"
req "$BASE/admin/aula-form.php" >/dev/null; T=$(csrf "$OUT")
igual "POST de criação SEM CSRF → 403" "403" "$(req -X POST "$BASE/admin/aula-form.php" --data-urlencode "titulo=Sem token")"
antes=$(dbq "SELECT COUNT(*) FROM aulas")
# Acentos são enviados já em UTF-8 percent-encoded (o curl do Windows não garante UTF-8 em argumentos soltos).
igual "link inválido → 200 (formulário com erro)" "200" "$(req -X POST "$BASE/admin/aula-form.php" --data "_csrf=$T&acao=salvar&titulo=Aula+inv%C3%A1lida&assunto_id=$AS1&link=https%3A%2F%2Fevil.com%2Fwatch%3Fv%3DjNQXAC9IVRw&ordem=0")"
contem "erro do link aparece" "Cole um link do YouTube"
contem "valor digitado (com acento) é mantido no formulário" "Aula inválida"
igual "nada foi gravado com link inválido" "$antes" "$(dbq "SELECT COUNT(*) FROM aulas")"
igual "assunto inexistente é recusado" "200" "$(req -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=Aula área ruim" --data-urlencode "assunto_id=999" --data-urlencode "link=jNQXAC9IVRw")"
contem "erro de assunto" "Escolha um dos assuntos"
igual "título curto é recusado" "200" "$(req -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=ab" --data-urlencode "assunto_id=$AS1" --data-urlencode "link=jNQXAC9IVRw")"
contem "erro de título" "3 a 160 caracteres"
igual "duração fora da faixa é recusada" "200" "$(req -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=Aula duração ruim" --data-urlencode "assunto_id=$AS1" --data-urlencode "link=jNQXAC9IVRw" --data-urlencode "duracao_min=9999")"
contem "erro de duração" "de 1 a 600"

req -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=previa" --data-urlencode "titulo=Prévia" --data-urlencode "assunto_id=$AS1" --data-urlencode "link=https://youtu.be/jNQXAC9IVRw?t=1m30s" >/dev/null
contem "pré-visualização mostra o player nocookie" "youtube-nocookie.com/embed/jNQXAC9IVRw"
contem "pré-visualização respeita o início do link (start=90)" "start=90"
igual "pré-visualização não grava nada" "$antes" "$(dbq "SELECT COUNT(*) FROM aulas")"

# Acentos em português: grava e lê de volta sem corromper (UTF-8 de ponta a ponta)
L=$(loc -X POST "$BASE/admin/aula-form.php" --data "_csrf=$T&acao=salvar&titulo=Fun%C3%A7%C3%B5es+do+2%C2%BA+grau+e+par%C3%A1bolas&assunto_id=$AS1&link=jNQXAC9IVRw&ordem=60&publicada=1")
IDU=$(dbq "SELECT id FROM aulas ORDER BY id DESC LIMIT 1")
igual "título com acentos gravado em UTF-8 correto" "Funções do 2º grau e parábolas" "$(dbq "SELECT titulo FROM aulas WHERE id=$IDU")"
curl -s -o "$OUT" "$BASE/aula.php?id=$IDU"; contem "página da aula exibe os acentos corretamente" "Funções do 2º grau e parábolas"
req -X POST "$BASE/admin/aula-excluir.php?id=$IDU" --data-urlencode "_csrf=$T" >/dev/null
igual "aula de acentos removida (limpeza do teste)" "0" "$(dbq "SELECT COUNT(*) FROM aulas WHERE id=$IDU")"

XSS='<script>alert(1)</script>Aula & "teste"'
L=$(loc -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=$XSS" --data-urlencode "assunto_id=$AS2" --data-urlencode "link=https://www.youtube.com/watch?v=jNQXAC9IVRw&t=45s" --data-urlencode "duracao_min=20" --data-urlencode "ordem=50" --data-urlencode "resumo=Linha 1<b>x</b>

Linha 2" --data-urlencode "publicada=1")
case "$L" in */admin/aulas.php) ok "criação válida redireciona para a lista";; *) falha "criação válida" "*/admin/aulas.php" "$L";; esac
ID=$(dbq "SELECT id FROM aulas ORDER BY id DESC LIMIT 1")
igual "aula gravada com o ID do YouTube (11 caracteres)" "jNQXAC9IVRw" "$(dbq "SELECT youtube_id FROM aulas WHERE id=$ID")"
igual "início 45 s veio do link" "45" "$(dbq "SELECT inicio_seg FROM aulas WHERE id=$ID")"
req "$BASE/admin/aulas.php?q=teste" >/dev/null
contem "mensagem de sucesso (flash)" "Aula cadastrada"
naocontem "HTML do título NÃO é executado na lista (admin)" "<script>alert(1)</script>"
contem "título aparece escapado na lista" "&lt;script&gt;alert(1)&lt;/script&gt;"

echo "== 6. Páginas públicas leem o banco"
limpar_jar_publico() { curl -s -o "$OUT" -w "%{http_code}" "$@"; }
igual "aula publicada abre (200)" "200" "$(limpar_jar_publico "$BASE/aula.php?id=$ID")"
naocontem "HTML do título escapado na página pública" "<script>alert(1)</script>"
contem "player nocookie na página da aula" "youtube-nocookie.com/embed/jNQXAC9IVRw"
contem "resumo em parágrafos, HTML escapado" "&lt;b&gt;x&lt;/b&gt;"
contem "link para assistir no YouTube" "https://www.youtube.com/watch?v=jNQXAC9IVRw"
igual "biblioteca pública lista a aula nova" "200" "$(limpar_jar_publico "$BASE/biblioteca.php?q=Aula+%26")"
contem "busca com & encontrou a aula nova (título escapado)" 'Aula &amp; &quot;teste&quot;'
igual "ID inexistente → 404" "404" "$(limpar_jar_publico "$BASE/aula.php?id=99999")"
igual "ID não numérico → 404" "404" "$(limpar_jar_publico "$BASE/aula.php?id=abc")"
igual "ID com SQL → 404 (ID estrito, sem erro)" "404" "$(limpar_jar_publico "$BASE/aula.php?id=1%20OR%201=1")"
igual "ID negativo → 404" "404" "$(limpar_jar_publico "$BASE/aula.php?id=-1")"
igual "ID decimal → 404" "404" "$(limpar_jar_publico "$BASE/aula.php?id=1.5")"
igual "ID como lista (id[]=1) → 404" "404" "$(limpar_jar_publico "$BASE/aula.php?id%5B%5D=1")"

echo "== 7. Editar e despublicar"
req "$BASE/admin/aula-form.php?id=$ID" >/dev/null; T=$(csrf "$OUT")
contem "edição carrega o link do vídeo" "watch?v=jNQXAC9IVRw"
contem "edição mostra a pré-visualização" "youtube-nocookie.com/embed"
igual "edição de ID inexistente → 404" "404" "$(req "$BASE/admin/aula-form.php?id=99999")"
L=$(loc -X POST "$BASE/admin/aula-form.php?id=$ID" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=Aula editada" --data-urlencode "assunto_id=$AS2" --data-urlencode "link=jNQXAC9IVRw" --data-urlencode "ordem=51")
case "$L" in */admin/aulas.php) ok "edição redireciona para a lista";; *) falha "edição" "*/admin/aulas.php" "$L";; esac
igual "título atualizado" "Aula editada" "$(dbq "SELECT titulo FROM aulas WHERE id=$ID")"
igual "despublicada (checkbox desmarcado)" "0" "$(dbq "SELECT publicada FROM aulas WHERE id=$ID")"
igual "aula despublicada some do público (404)" "404" "$(limpar_jar_publico "$BASE/aula.php?id=$ID")"
igual "mas o admin logado vê o rascunho na URL pública (200)" "200" "$(req "$BASE/aula.php?id=$ID")"
contem "rascunho é identificado como tal" "Rascunho."
limpar_jar_publico "$BASE/biblioteca.php?q=Aula+editada" >/dev/null
contem "e some da biblioteca pública (busca não acha)" "Nenhuma aula encontrada"
req "$BASE/admin/aulas.php?pub=0" >/dev/null
contem "mas aparece nos rascunhos do admin" "Aula editada"

echo "== 8. Busca e filtros (injeção e curingas)"
igual "busca com aspas e SQL não quebra (200)" "200" "$(req "$BASE/admin/aulas.php?q=%27%20OR%201%3D1%20--")"
contem "mostra 'Nenhuma aula' (não vazou tudo)" "Nenhuma aula encontrada"
igual "curinga % é tratado como texto" "200" "$(req "$BASE/admin/aulas.php?q=%25")"
contem "'%' literal não casa com tudo" "Nenhuma aula encontrada"
igual "ordenação fora da lista é ignorada (200)" "200" "$(req "$BASE/admin/aulas.php?ordem=titulo%3BDROP%20TABLE%20aulas&dir=desc")"
igual "a tabela aulas continua existindo" "1" "$(dbq "SELECT COUNT(*) FROM sqlite_master WHERE name='aulas'")"
igual "página gigante é limitada (200)" "200" "$(req "$BASE/admin/aulas.php?pagina=999999")"

echo "== 8b. Ordenação e busca sem acento"
for col in ordem titulo assunto area min; do
  igual "biblioteca ordena por $col (200)" "200" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/biblioteca.php?ordem=$col&dir=desc")"
done
igual "ordenar por duração no admin (200)" "200" "$(req "$BASE/admin/aulas.php?ordem=min&dir=asc")"
curl -s -o "$OUT" "$BASE/biblioteca.php?q=cinematica"; naocontem "busca 'cinematica' (sem acento) acha a aula" "Nenhuma aula encontrada"
curl -s -o "$OUT" "$BASE/biblioteca.php?q=FUN%C3%87%C3%83O"; naocontem "busca 'FUNÇÃO' (maiúscula com acento) acha aulas" "Nenhuma aula encontrada"

echo "== 9. Excluir"
igual "tela de confirmação abre (200)" "200" "$(req "$BASE/admin/aula-excluir.php?id=$ID")"
contem "pede confirmação" "Esta ação não pode ser desfeita"
T=$(csrf "$OUT")
igual "GET NÃO exclui (a aula ainda existe)" "1" "$(dbq "SELECT COUNT(*) FROM aulas WHERE id=$ID")"
igual "POST de exclusão SEM CSRF → 403" "403" "$(req -X POST "$BASE/admin/aula-excluir.php?id=$ID")"
igual "continua existindo após o 403" "1" "$(dbq "SELECT COUNT(*) FROM aulas WHERE id=$ID")"
L=$(loc -X POST "$BASE/admin/aula-excluir.php?id=$ID" --data-urlencode "_csrf=$T")
case "$L" in */admin/aulas.php) ok "exclusão redireciona para a lista";; *) falha "exclusão" "*/admin/aulas.php" "$L";; esac
igual "aula excluída do banco" "0" "$(dbq "SELECT COUNT(*) FROM aulas WHERE id=$ID")"

echo "== 9b. A área da aula vem do assunto"
req "$BASE/admin/aula-form.php" >/dev/null; T=$(csrf "$OUT")
# O formulário não aceita escolher área: mesmo mandando area_id, vale a área do assunto escolhido.
L=$(loc -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=Aula de teste da area" --data-urlencode "assunto_id=$AS2" --data-urlencode "area_id=1" --data-urlencode "link=jNQXAC9IVRw" --data-urlencode "canal=Canal de teste" --data-urlencode "titulo_video=Titulo original" --data-urlencode "publicada=1")
IDA=$(dbq "SELECT id FROM aulas ORDER BY id DESC LIMIT 1")
igual "área da aula = área do assunto (Natureza), mesmo com area_id forjado" "natureza" "$(dbq "SELECT ar.slug FROM aulas a JOIN areas ar ON ar.id=a.area_id WHERE a.id=$IDA")"
igual "canal gravado" "Canal de teste" "$(dbq "SELECT canal FROM aulas WHERE id=$IDA")"
igual "aula nova nasce NÃO revisada" "0" "$(dbq "SELECT revisada FROM aulas WHERE id=$IDA")"
curl -s -o "$OUT" "$BASE/aula.php?id=$IDA"; contem "aula pública avisa que não foi revisada" "ainda não revisado"
contem "aula pública mostra o canal" "Canal de teste"

echo "== 9c. Progresso do aluno (modo de aluno único)"
JARP="$TMP/jarp"; : > "$JARP"
rq() { curl -s -c "$JARP" -b "$JARP" -o "$OUT" -w "%{http_code}" "$@"; }
rq "$BASE/aula.php?id=$IDA" >/dev/null; TP=$(csrf "$OUT")
[ -n "$TP" ] && ok "página da aula traz token CSRF para o botão" || falha "CSRF na aula" "token" "vazio"
contem "botão 'Marcar como concluída' presente" "Marcar como concluída"
igual "POST de progresso SEM CSRF → 403" "403" "$(rq -X POST "$BASE/progresso.php" --data-urlencode "aula_id=$IDA" --data-urlencode "status=concluida")"
igual "GET em progresso.php → 405" "405" "$(rq "$BASE/progresso.php")"
igual "status inválido → 400" "400" "$(rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=hackeado")"
igual "aula inexistente → 400" "400" "$(rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=99999" --data-urlencode "status=concluida")"
igual "nada foi gravado até aqui" "0" "$(dbq "SELECT COUNT(*) FROM progresso WHERE aula_id=$IDA")"
igual "marcar como em andamento → 303" "303" "$(rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=andamento")"
igual "status gravado: andamento" "andamento" "$(dbq "SELECT status FROM progresso WHERE aula_id=$IDA")"
igual "marcar como concluída → 303" "303" "$(rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=concluida")"
igual "status gravado: concluida" "concluida" "$(dbq "SELECT status FROM progresso WHERE aula_id=$IDA")"
rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=andamento" >/dev/null
igual "'andamento' não rebaixa uma aula concluída" "concluida" "$(dbq "SELECT status FROM progresso WHERE aula_id=$IDA")"
rq "$BASE/aula.php?id=$IDA" >/dev/null; contem "aula mostra o chip Concluída" "Concluída"
rq "$BASE/painel.php" >/dev/null; contem "painel conta aulas concluídas" "aulas concluídas"
rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=nova" >/dev/null
igual "desmarcar remove o progresso" "0" "$(dbq "SELECT COUNT(*) FROM progresso WHERE aula_id=$IDA")"
rq -X POST "$BASE/progresso.php" --data-urlencode "_csrf=$TP" --data-urlencode "aula_id=$IDA" --data-urlencode "status=concluida" >/dev/null
req -X POST "$BASE/admin/aula-excluir.php?id=$IDA" --data-urlencode "_csrf=$T" >/dev/null
igual "excluir a aula apaga o progresso dela (ON DELETE CASCADE)" "0" "$(dbq "SELECT COUNT(*) FROM progresso WHERE aula_id=$IDA")"

echo "== 9d. CRUD de assuntos"
igual "lista de assuntos abre (200)" "200" "$(req "$BASE/admin/assuntos.php")"
contem "lista mostra a página" "Gerenciar assuntos"
req "$BASE/admin/assunto-form.php" >/dev/null; T=$(csrf "$OUT")
AREA_MT=$(dbq "SELECT id FROM areas WHERE slug='matematica'")
antes_a=$(dbq "SELECT COUNT(*) FROM assuntos")
igual "POST de assunto SEM CSRF → 403" "403" "$(req -X POST "$BASE/admin/assunto-form.php" --data-urlencode "nome=Sem token")"
igual "assunto sem nome → 200 com erro" "200" "$(req -X POST "$BASE/admin/assunto-form.php" --data-urlencode "_csrf=$T" --data-urlencode "nome=" --data-urlencode "area_id=$AREA_MT")"
contem "erro do nome" "Informe o nome do assunto"
igual "área inexistente é recusada" "200" "$(req -X POST "$BASE/admin/assunto-form.php" --data-urlencode "_csrf=$T" --data-urlencode "nome=Assunto de teste" --data-urlencode "area_id=999")"
contem "erro da área" "Escolha uma das áreas"
igual "endereço inválido é recusado" "200" "$(req -X POST "$BASE/admin/assunto-form.php" --data-urlencode "_csrf=$T" --data-urlencode "nome=Assunto de teste" --data-urlencode "area_id=$AREA_MT" --data-urlencode "slug=Com Espaço")"
contem "erro do endereço" "letras minúsculas, números e hífen"
igual "nada gravado com erros" "$antes_a" "$(dbq "SELECT COUNT(*) FROM assuntos")"
L=$(loc -X POST "$BASE/admin/assunto-form.php" --data-urlencode "_csrf=$T" --data-urlencode "nome=Assunto de teste" --data-urlencode "area_id=$AREA_MT" --data-urlencode "descricao=Descricao do assunto de teste.")
case "$L" in */admin/assuntos.php) ok "criação de assunto redireciona para a lista";; *) falha "criação de assunto" "*/admin/assuntos.php" "$L";; esac
IDS=$(dbq "SELECT id FROM assuntos ORDER BY id DESC LIMIT 1")
igual "endereço gerado do nome" "assunto-de-teste" "$(dbq "SELECT slug FROM assuntos WHERE id=$IDS")"
igual "endereço repetido na mesma área é recusado" "200" "$(req -X POST "$BASE/admin/assunto-form.php" --data-urlencode "_csrf=$T" --data-urlencode "nome=Outro" --data-urlencode "area_id=$AREA_MT" --data-urlencode "slug=assunto-de-teste")"
contem "erro de endereço repetido" "Já existe um assunto"
req "$BASE/admin/assuntos.php" >/dev/null; contem "assunto novo aparece na lista" "Assunto de teste"
# assunto com aula não pode ser excluído; uma aula nova nele serve de prova
L=$(loc -X POST "$BASE/admin/aula-form.php" --data-urlencode "_csrf=$T" --data-urlencode "acao=salvar" --data-urlencode "titulo=Aula no assunto novo" --data-urlencode "assunto_id=$IDS" --data-urlencode "link=jNQXAC9IVRw")
IDN=$(dbq "SELECT id FROM aulas ORDER BY id DESC LIMIT 1")
igual "aula criada no assunto novo" "$IDS" "$(dbq "SELECT assunto_id FROM aulas WHERE id=$IDN")"
req "$BASE/admin/assunto-excluir.php?id=$IDS" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/admin/assunto-excluir.php?id=$IDS" --data-urlencode "_csrf=$T" >/dev/null
igual "assunto com aulas NÃO é excluído" "1" "$(dbq "SELECT COUNT(*) FROM assuntos WHERE id=$IDS")"
# mudar a área do assunto leva as aulas junto
AREA_RED=$(dbq "SELECT id FROM areas WHERE slug='redacao'")
req "$BASE/admin/assunto-form.php?id=$IDS" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/admin/assunto-form.php?id=$IDS" --data-urlencode "_csrf=$T" --data-urlencode "nome=Assunto de teste" --data-urlencode "area_id=$AREA_RED" --data-urlencode "slug=assunto-de-teste" --data-urlencode "ordem=9" >/dev/null
igual "mudar a área do assunto leva a aula junto" "$AREA_RED" "$(dbq "SELECT area_id FROM aulas WHERE id=$IDN")"
req -X POST "$BASE/admin/aula-excluir.php?id=$IDN" --data-urlencode "_csrf=$T" >/dev/null
req "$BASE/admin/assunto-excluir.php?id=$IDS" >/dev/null; T=$(csrf "$OUT")
igual "GET NÃO exclui o assunto" "1" "$(dbq "SELECT COUNT(*) FROM assuntos WHERE id=$IDS")"
req -X POST "$BASE/admin/assunto-excluir.php?id=$IDS" --data-urlencode "_csrf=$T" >/dev/null
igual "assunto vazio é excluído" "0" "$(dbq "SELECT COUNT(*) FROM assuntos WHERE id=$IDS")"

echo "== 9e. Integridade do conteúdo instalado"
igual "toda aula está na mesma área do seu assunto" "0" "$(dbq "SELECT COUNT(*) FROM aulas a JOIN assuntos s ON s.id=a.assunto_id WHERE a.area_id <> s.area_id")"
igual "nenhum vídeo repetido" "0" "$(dbq "SELECT COUNT(*) FROM (SELECT youtube_id FROM aulas GROUP BY youtube_id HAVING COUNT(*)>1)")"
igual "todo assunto tem pelo menos uma aula" "0" "$(dbq "SELECT COUNT(*) FROM assuntos s WHERE NOT EXISTS (SELECT 1 FROM aulas a WHERE a.assunto_id=s.id)")"
igual "toda área tem aulas" "0" "$(dbq "SELECT COUNT(*) FROM areas ar WHERE NOT EXISTS (SELECT 1 FROM aulas a WHERE a.area_id=ar.id)")"
igual "só as 30 aulas acrescentadas em 19/12/2026 estão por revisar (as 42 primeiras foram aprovadas pelo Rodrigo em 18/12/2026)" "30" "$(dbq "SELECT COUNT(*) FROM aulas WHERE revisada=0")"
igual "assuntos de Matemática têm habilidades da Matriz" "0" "$(dbq "SELECT COUNT(*) FROM assuntos s JOIN areas ar ON ar.id=s.area_id WHERE ar.slug='matematica' AND NOT EXISTS (SELECT 1 FROM assunto_habilidade ah WHERE ah.assunto_id=s.id)")"
igual "fonte da Matriz registrada nos metadados" "1" "$(dbq "SELECT COUNT(*) FROM metadados WHERE chave='matriz_documento'")"

echo "== 10. Aluno (sem permissão de admin)"
"${PHP[@]}" -r '$p=new PDO("sqlite:".$argv[1]); $p->prepare("INSERT OR IGNORE INTO usuarios (nome,email,senha_hash,papel,ativo,criado_em) VALUES (?,?,?,?,1,?)")->execute(["Aluno Teste","aluno@teste.local",password_hash("SenhaAluno#123",PASSWORD_DEFAULT),"aluno",time()]);' "$DB"
limpar_jar
req "$BASE/entrar.php" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/entrar.php" --data-urlencode "_csrf=$T" --data-urlencode "email=aluno@teste.local" --data-urlencode "senha=SenhaAluno#123" >/dev/null
igual "aluno logado NÃO acessa admin/aulas (403)" "403" "$(req "$BASE/admin/aulas.php")"
igual "aluno NÃO acessa o formulário (403)" "403" "$(req "$BASE/admin/aula-form.php")"
igual "aluno NÃO acessa exclusão (403)" "403" "$(req "$BASE/admin/aula-excluir.php?id=1")"
req "$BASE/biblioteca.php" >/dev/null
naocontem "menu do aluno NÃO mostra 'Gerenciar aulas'" "Gerenciar aulas"

echo "== 11. Sair e sessão"
limpar_jar
req "$BASE/admin/login.php" >/dev/null; T=$(csrf "$OUT")
req -X POST "$BASE/admin/login.php" --data-urlencode "_csrf=$T" --data-urlencode "email=$ADMIN_EMAIL" --data-urlencode "senha=$ADMIN_SENHA" >/dev/null
igual "logado (200)" "200" "$(req "$BASE/admin/aulas.php")"
T=$(csrf "$OUT")
igual "sair SEM CSRF → 403" "403" "$(req -X POST "$BASE/admin/sair.php")"
igual "sair com CSRF → 303" "303" "$(req -X POST "$BASE/admin/sair.php" --data-urlencode "_csrf=$T")"
igual "depois de sair, admin pede login (303)" "303" "$(req "$BASE/admin/aulas.php")"

echo "== 12. Cabeçalhos e cookie"
curl -s -D "$TMP/h2" -o /dev/null "$BASE/index.php"
grep -qi "content-security-policy:.*frame-src https://www.youtube-nocookie.com" "$TMP/h2" && ok "CSP libera só o player nocookie" || falha "CSP" "frame-src nocookie" "ausente"
grep -qi "x-content-type-options: nosniff" "$TMP/h2" && ok "nosniff" || falha "nosniff" "presente" "ausente"
grep -qi "x-powered-by" "$TMP/h2" && falha "não anuncia a versão do PHP" "sem X-Powered-By" "presente" || ok "não anuncia a versão do PHP"
grep -qi "set-cookie" "$TMP/h2" && falha "visitante anônimo NÃO ganha cookie de sessão" "sem Set-Cookie" "com Set-Cookie" || ok "visitante anônimo não ganha cookie de sessão"
curl -s -D "$TMP/h3" -o /dev/null "$BASE/admin/login.php"
grep -i "^set-cookie: tutor_sessao" "$TMP/h3" | grep -qi "httponly" && ok "cookie de sessão é HttpOnly" || falha "HttpOnly" "presente" "ausente"
grep -i "^set-cookie: tutor_sessao" "$TMP/h3" | grep -qi "samesite=lax" && ok "cookie de sessão é SameSite=Lax" || falha "SameSite" "Lax" "ausente"
grep -qi "cache-control:.*no-store" "$TMP/h3" && ok "login com Cache-Control: no-store" || falha "no-store" "presente" "ausente"

rm -rf "$TMP"
echo
echo "RESULTADO: $OK ok, $FALHA falhas"
[ "$FALHA" -eq 0 ]
