"""Login com o Google no site PHP, contra um "Google falso" local (sem rede, sem credenciais reais).

O provedor falso valida o que o Google de verdade valida: client_id e client_secret, redirect_uri idêntico, PKCE (S256),
código de uso único. Assim dá para testar os caminhos ruins (token de outro app, expirado, nonce trocado, e-mail não
verificado, state errado, repetição) e a regra de que o Google nunca vira administrador.
"""
from __future__ import annotations

import base64
import hashlib
import http.cookiejar
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PHP = shutil.which("php")
CLIENT_ID, CLIENT_SECRET = "cliente-de-teste.apps.googleusercontent.com", "segredo-de-teste"

pytestmark = pytest.mark.skipif(PHP is None or not (SITE / "database" / "semente.json").exists(),
                                reason="PHP ou a semente do site não estão disponíveis")


def _b64(d: bytes) -> str:
    return base64.urlsafe_b64encode(d).rstrip(b"=").decode()


def _php_args() -> list[str]:
    mods = subprocess.run([PHP, "-m"], capture_output=True, text=True, encoding="utf-8").stdout.lower()
    return [x for ext in ("pdo_sqlite", "sqlite3", "mbstring", "curl") if ext not in mods for x in ("-d", f"extension={ext}")]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class GoogleFalso:
    """Servidor mínimo com /auth e /token. `claims` define o que o próximo token terá."""

    def __init__(self):
        self.codigos: dict[str, dict] = {}
        self.redirect_uri = ""
        self.claims: dict = {}
        self.porta = _free_port()
        falso = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # silencia
                pass

            def _json(self, status, corpo):
                dados = json.dumps(corpo).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

            def do_GET(self):
                url = urllib.parse.urlparse(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
                if url.path != "/auth":
                    return self._json(404, {})
                erros = []
                if q.get("client_id") != CLIENT_ID:
                    erros.append("client_id")
                if q.get("redirect_uri") != falso.redirect_uri:
                    erros.append("redirect_uri")
                if q.get("response_type") != "code" or q.get("code_challenge_method") != "S256" or not q.get("code_challenge"):
                    erros.append("pkce")
                if "openid" not in q.get("scope", "").split() or "calendar" in q.get("scope", ""):
                    erros.append("escopo")
                if not q.get("state") or not q.get("nonce"):
                    erros.append("state/nonce")
                if erros:
                    return self._json(400, {"erro": erros})
                codigo = secrets.token_hex(12)
                falso.codigos[codigo] = {"challenge": q["code_challenge"], "nonce": q["nonce"], "usado": False}
                destino = falso.redirect_uri + "?" + urllib.parse.urlencode({"code": codigo, "state": q["state"]})
                self.send_response(303)
                self.send_header("Location", destino)
                self.end_headers()

            def do_POST(self):
                tam = int(self.headers.get("Content-Length", 0))
                f = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(tam).decode()).items()}
                reg = falso.codigos.get(f.get("code", ""))
                if (self.path != "/token" or reg is None or reg["usado"] or f.get("client_id") != CLIENT_ID
                        or f.get("client_secret") != CLIENT_SECRET or f.get("redirect_uri") != falso.redirect_uri
                        or f.get("grant_type") != "authorization_code"
                        or _b64(hashlib.sha256(f.get("code_verifier", "").encode()).digest()) != reg["challenge"]):
                    return self._json(400, {"error": "invalid_grant"})
                reg["usado"] = True
                agora = int(time.time())
                claims = {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "1234567890", "email": "aluna@example.com",
                          "email_verified": True, "name": "Aluna de Teste", "iat": agora, "exp": agora + 3600, "nonce": reg["nonce"]}
                claims.update(falso.claims)
                jwt = ".".join([_b64(b'{"alg":"RS256","typ":"JWT"}'), _b64(json.dumps(claims).encode()), _b64(b"assinatura")])
                self._json(200, {"id_token": jwt, "access_token": "nao-usado", "token_type": "Bearer"})

        self.srv = ThreadingHTTPServer(("127.0.0.1", self.porta), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


@pytest.fixture(scope="module")
def ambiente(tmp_path_factory):
    db = tmp_path_factory.mktemp("g") / "g.sqlite"
    r = subprocess.run([PHP, *_php_args(), str(SITE / "database" / "instalar.php"), f"--db={db}", "--email=chefe@example.com"],
                       capture_output=True, text=True, encoding="utf-8", cwd=SITE)
    assert r.returncode == 0, r.stderr
    falso = GoogleFalso()
    porta = _free_port()
    base = f"http://127.0.0.1:{porta}"
    falso.redirect_uri = f"{base}/google-callback.php"
    app = db.parent / "app.db"       # banco do app de questões do DONO do computador: em modo público não pode aparecer
    con = sqlite3.connect(app)
    con.executescript("CREATE TABLE skills (id INTEGER PRIMARY KEY, codigo TEXT, descricao TEXT);"
                      "CREATE TABLE study_plan (id INTEGER PRIMARY KEY, data TEXT, skill_id INTEGER, tipo TEXT, duracao_min INTEGER, quantidade INTEGER, feito INTEGER DEFAULT 0);"
                      "CREATE TABLE mock_exams (id INTEGER PRIMARY KEY, modo TEXT, data TEXT, ano INTEGER, fim TEXT, nota_por_area TEXT);"
                      "CREATE TABLE attempts (id INTEGER PRIMARY KEY, criado_em TEXT, acertou INTEGER);"
                      "CREATE TABLE student_skill (skill_id INTEGER);"
                      "INSERT INTO skills VALUES (1, 'H777', 'Habilidade secreta do dono');")
    hoje = time.strftime("%Y-%m-%d")
    con.execute("INSERT INTO study_plan (data, skill_id, tipo, duracao_min, quantidade) VALUES (?, 1, 'reforco', 9, 3)", (hoje,))
    con.commit()
    con.close()
    env = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", "TUTOR_APP_DB": str(app),
           "TUTOR_ALUNO_UNICO": "0", "TUTOR_GOOGLE_CLIENT_ID": CLIENT_ID, "TUTOR_GOOGLE_CLIENT_SECRET": CLIENT_SECRET,
           "TUTOR_GOOGLE_REDIRECT_URI": falso.redirect_uri, "TUTOR_GOOGLE_AUTH_URL": f"http://127.0.0.1:{falso.porta}/auth",
           "TUTOR_GOOGLE_TOKEN_URL": f"http://127.0.0.1:{falso.porta}/token"}
    proc = subprocess.Popen([PHP, *_php_args(), "-S", f"127.0.0.1:{porta}", "-t", str(SITE / "public"), str(SITE / "roteador.php")],
                            cwd=SITE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/index.php", timeout=1).read()
            break
        except Exception:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("o servidor PHP não subiu")
    senha = re.search(r"senha:\s+(\S+)", r.stdout).group(1)
    yield {"base": base, "falso": falso, "db": db, "admin_email": "chefe@example.com", "admin_senha": senha}
    proc.terminate()
    proc.wait(timeout=5)
    falso.srv.shutdown()


class SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def cliente():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), SemRedirect)


def pedir(op, url, dados=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    try:
        r = op.open(urllib.request.Request(url, data=corpo), timeout=8)
        return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def entrar(amb, op=None, **claims):
    """Percorre o fluxo inteiro e devolve (cliente, status e corpo do retorno do Google)."""
    amb["falso"].claims = claims
    op = op or cliente()
    st, h, _ = pedir(op, amb["base"] + "/google-entrar.php")
    assert st == 303 and h["Location"].startswith(f"http://127.0.0.1:{amb['falso'].porta}/auth"), (st, h)
    st, h, corpo = pedir(cliente(), h["Location"])           # o navegador vai ao Google (sem os cookies do site)
    assert st == 303, corpo
    amb["ultimo_retorno"] = h["Location"]
    st, h, corpo = pedir(op, h["Location"])                    # e o Google devolve a pessoa ao site
    return op, st, h, corpo


def banco(amb):
    con = sqlite3.connect(amb["db"])
    con.row_factory = sqlite3.Row
    return con


def csrf(html):
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)


def test_fluxo_completo_cria_o_aluno_e_abre_a_sessao(ambiente):
    op, st, h, _ = entrar(ambiente, sub="g-feliz", email="feliz@example.com", name="Maria Feliz")
    assert st == 303 and h["Location"].endswith("/painel.php")
    st, _, painel = pedir(op, ambiente["base"] + "/painel.php")
    assert st == 200 and "Maria Feliz" in painel and "Você entrou como Maria Feliz" in painel
    u = banco(ambiente).execute("SELECT * FROM usuarios WHERE google_sub = 'g-feliz'").fetchone()
    assert u["papel"] == "aluno" and u["email"] == "feliz@example.com" and u["ativo"] == 1


def test_o_google_nunca_vira_administrador(ambiente):
    op, *_ = entrar(ambiente, sub="g-admin1", email="outro@example.com")
    assert pedir(op, ambiente["base"] + "/admin/aulas.php")[0] == 403
    assert pedir(op, ambiente["base"] + "/admin/assuntos.php")[0] == 403


def test_email_de_administrador_e_recusado_e_a_conta_nao_muda(ambiente):
    antes = banco(ambiente).execute("SELECT id, papel, google_sub, nome FROM usuarios WHERE email = 'chefe@example.com'").fetchone()
    op, st, _, corpo = entrar(ambiente, sub="g-ladrao", email="chefe@example.com", name="Invasor")
    assert st == 403 and "administração" in corpo
    depois = banco(ambiente).execute("SELECT id, papel, google_sub, nome FROM usuarios WHERE email = 'chefe@example.com'").fetchone()
    assert tuple(antes) == tuple(depois), "a conta do administrador não pode ser ligada ao Google nem renomeada"
    assert pedir(op, ambiente["base"] + "/admin/aulas.php")[0] in (303, 403), "sem sessão aberta"


@pytest.mark.parametrize("claims,trecho", [
    ({"aud": "outro-aplicativo"}, "não é para este aplicativo"),
    ({"exp": 1000}, "expirado"),
    ({"nonce": "nonce-de-outra-tentativa"}, "nonce"),
    ({"email_verified": False}, "não confirmou"),
    ({"iss": "https://evil.example"}, "emissor"),
    ({"email": "isso-nao-e-email"}, "e-mail válido"),
    ({"sub": ""}, "e-mail válido"),
])
def test_tokens_ruins_sao_recusados_e_ninguem_entra(ambiente, claims, trecho):
    n = banco(ambiente).execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    op, st, _, corpo = entrar(ambiente, **claims)
    assert st == 400 and trecho in corpo
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == n
    assert "Minha conta" not in pedir(op, ambiente["base"] + "/painel.php")[2] and pedir(op, ambiente["base"] + "/conta.php")[0] == 303


def test_state_errado_e_recusado(ambiente):
    ambiente["falso"].claims = {}
    op = cliente()
    _, h, _ = pedir(op, ambiente["base"] + "/google-entrar.php")
    _, h2, _ = pedir(cliente(), h["Location"])
    adulterado = re.sub(r"state=[^&]+", "state=adulterado", h2["Location"])
    st, _, corpo = pedir(op, adulterado)
    assert st == 400 and "não confere" in corpo


def test_retorno_sem_ter_comecado_ou_repetido_e_recusado(ambiente):
    ambiente["falso"].claims = {}
    st, _, _ = pedir(cliente(), ambiente["base"] + "/google-callback.php?code=abc&state=xyz")
    assert st == 400
    op, st, _, _ = entrar(ambiente, sub="g-replay", email="replay@example.com")
    assert st == 303
    # repetir o mesmo retorno: o state é de uso único e o código do Google também
    st, _, corpo = pedir(op, ambiente["ultimo_retorno"])
    assert st == 400 and "expirou ou não confere" in corpo


def test_pedido_do_usuario_cancelando_no_google(ambiente):
    op = cliente()
    pedir(op, ambiente["base"] + "/google-entrar.php")
    st, _, corpo = pedir(op, ambiente["base"] + "/google-callback.php?error=access_denied")
    assert st == 400 and "cancelado" in corpo


def test_cada_aluno_tem_o_proprio_progresso(ambiente):
    base = ambiente["base"]
    a, *_ = entrar(ambiente, sub="g-ana", email="ana@example.com", name="Ana")
    b, *_ = entrar(ambiente, sub="g-bia", email="bia@example.com", name="Bia")
    anonimo = cliente()
    # visitante sem login, instalação pública (aluno único desligado): sem progresso
    assert "Marcar como concluída" not in pedir(anonimo, f"{base}/aula.php?id=1")[2]
    # Ana conclui a aula 1
    tok = csrf(pedir(a, f"{base}/aula.php?id=1")[2])
    assert pedir(a, f"{base}/progresso.php", {"_csrf": tok, "aula_id": "1", "status": "concluida"})[0] == 303
    assert "Desmarcar conclusão" in pedir(a, f"{base}/aula.php?id=1")[2]
    assert "Marcar como concluída" in pedir(b, f"{base}/aula.php?id=1")[2], "a Bia não herda o progresso da Ana"
    con = banco(ambiente)
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id = (SELECT id FROM usuarios WHERE google_sub='g-ana')").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id = (SELECT id FROM usuarios WHERE google_sub='g-bia')").fetchone()[0] == 0
    # visitante sem login não consegue gravar progresso
    assert pedir(anonimo, f"{base}/progresso.php", {"aula_id": "1", "status": "concluida"})[0] in (403, 404)


def test_conta_exige_login_e_guarda_a_escolha_dos_lembretes(ambiente):
    base = ambiente["base"]
    assert pedir(cliente(), f"{base}/conta.php")[0] == 303
    op, *_ = entrar(ambiente, sub="g-lemb", email="lemb@example.com", name="Lia")
    st, _, pg = pedir(op, f"{base}/conta.php")
    assert st == 200 and "lemb@example.com" in pg and "não tem servidor de e-mail configurado" in pg
    assert pedir(op, f"{base}/conta.php", {"acao": "lembretes", "lembretes": "1"})[0] == 403, "sem token CSRF"
    pedir(op, f"{base}/conta.php", {"_csrf": csrf(pg), "acao": "lembretes", "lembretes": "1"})
    assert banco(ambiente).execute("SELECT lembretes FROM usuarios WHERE google_sub='g-lemb'").fetchone()[0] == 1
    pedir(op, f"{base}/conta.php", {"_csrf": csrf(pedir(op, f'{base}/conta.php')[2]), "acao": "lembretes"})
    assert banco(ambiente).execute("SELECT lembretes FROM usuarios WHERE google_sub='g-lemb'").fetchone()[0] == 0


def test_excluir_a_conta_apaga_os_dados(ambiente):
    base = ambiente["base"]
    op, *_ = entrar(ambiente, sub="g-sai", email="sai@example.com", name="Saulo")
    tok = csrf(pedir(op, f"{base}/aula.php?id=2")[2])
    pedir(op, f"{base}/progresso.php", {"_csrf": tok, "aula_id": "2", "status": "concluida"})
    uid = banco(ambiente).execute("SELECT id FROM usuarios WHERE google_sub='g-sai'").fetchone()[0]
    tok = csrf(pedir(op, f"{base}/conta.php")[2])
    assert pedir(op, f"{base}/conta.php", {"_csrf": tok, "acao": "excluir"})[0] == 303     # sem marcar a confirmação, não apaga
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 1
    tok = csrf(pedir(op, f"{base}/conta.php")[2])
    assert pedir(op, f"{base}/conta.php", {"_csrf": tok, "acao": "excluir", "confirmo": "1"})[0] == 303
    con = banco(ambiente)
    assert con.execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id=?", (uid,)).fetchone()[0] == 0


def test_a_chave_do_google_nunca_aparece_nas_paginas(ambiente):
    for caminho in ("/index.php", "/google-entrar.php", "/painel.php"):
        corpo = pedir(cliente(), ambiente["base"] + caminho)[2]
        assert CLIENT_SECRET not in corpo
    _, h, _ = pedir(cliente(), ambiente["base"] + "/google-entrar.php")
    assert CLIENT_SECRET not in h["Location"] and "code_challenge" in h["Location"] and "nonce=" in h["Location"]


def test_botao_do_google_aparece_so_quando_configurado(ambiente):
    # o cabeçalho leva à página de entrada, e nela o botão do Google aparece quando o Google está configurado
    assert 'href="/entrar.php"' in pedir(cliente(), ambiente["base"] + "/index.php")[2]
    assert "Entrar com o Google" in pedir(cliente(), ambiente["base"] + "/entrar.php")[2]


def test_em_modo_publico_o_plano_e_os_provoes_do_dono_nao_aparecem(ambiente):
    """O banco do app Python é do dono do computador. Uma instalação pública nunca pode mostrá-lo a estranhos."""
    base = ambiente["base"]
    op, *_ = entrar(ambiente, sub="g-curiosa", email="curiosa@example.com", name="Curiosa")
    for pagina in ("/painel.php", "/calendario.php", "/aula.php?id=1"):
        corpo = pedir(op, base + pagina)[2]
        assert "H777" not in corpo and "Habilidade secreta" not in corpo, pagina
        assert "Pratique com questões no app" not in corpo and "127.0.0.1:8000" not in corpo, pagina
    assert "Plano de estudo" not in pedir(op, base + "/painel.php")[2]
    assert pedir(op, base + "/calendario-ics.php")[0] == 404, "nada do plano do dono vai para o .ics"


def test_politica_de_privacidade_e_publica_e_honesta(ambiente):
    st, h, corpo = pedir(cliente(), ambiente["base"] + "/privacidade.php")
    assert st == 200 and "Política de privacidade" in corpo
    assert "X-Robots-Tag" not in h, "a página precisa poder ser lida pelo Google"
    for frase in ("não vendemos", "openid", "excluir a conta", "LGPD", "youtube-nocookie.com"):
        assert frase.lower() in corpo.lower(), frase
    assert "Privacidade" in pedir(cliente(), ambiente["base"] + "/index.php")[2], "link no rodapé"


def entrar_admin(amb):
    op = cliente()
    tok = csrf(pedir(op, amb["base"] + "/admin/login.php")[2])
    st, h, _ = pedir(op, amb["base"] + "/admin/login.php", {"_csrf": tok, "email": amb["admin_email"], "senha": amb["admin_senha"]})
    assert st == 303, "login de administrador falhou"
    return op


def test_admin_ve_so_o_email_das_contas_de_aluno(ambiente):
    entrar(ambiente, sub="sub-secreto-777", email="visivel@example.com", name="Nome Muito Secreto")
    adm = entrar_admin(ambiente)
    st, _, pg = pedir(adm, ambiente["base"] + "/admin/contas.php")
    assert st == 200 and "visivel@example.com" in pg
    assert "Nome Muito Secreto" not in pg and "sub-secreto-777" not in pg, "só o e-mail é mostrado"
    assert ambiente["admin_email"] not in pg, "contas de administração não aparecem na lista"
    assert "Gerenciar contas" in pg


def test_pagina_de_contas_so_para_o_administrador(ambiente):
    assert pedir(cliente(), ambiente["base"] + "/admin/contas.php")[0] == 303
    aluno, *_ = entrar(ambiente, sub="g-curioso", email="curioso@example.com")
    assert pedir(aluno, ambiente["base"] + "/admin/contas.php")[0] == 403
    assert pedir(aluno, ambiente["base"] + "/admin/conta-excluir.php?id=1")[0] == 403


def test_excluir_conta_pelo_admin_apaga_a_conta_e_o_progresso_e_derruba_a_sessao(ambiente):
    base = ambiente["base"]
    aluno, *_ = entrar(ambiente, sub="g-sera-excluida", email="excluir@example.com")
    pedir(aluno, f"{base}/progresso.php", {"_csrf": csrf(pedir(aluno, f"{base}/aula.php?id=3")[2]), "aula_id": "3", "status": "concluida"})
    con = banco(ambiente)
    uid = con.execute("SELECT id FROM usuarios WHERE email='excluir@example.com'").fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id=?", (uid,)).fetchone()[0] == 1
    adm = entrar_admin(ambiente)
    st, _, conf = pedir(adm, f"{base}/admin/conta-excluir.php?id={uid}")
    assert st == 200 and "excluir@example.com" in conf and "Excluir conta" in conf
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 1, "abrir a confirmação não exclui"
    assert pedir(adm, f"{base}/admin/conta-excluir.php?id={uid}", {"acao": "x"})[0] == 403, "sem token CSRF não exclui"
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 1
    st, h, _ = pedir(adm, f"{base}/admin/conta-excluir.php?id={uid}", {"_csrf": csrf(conf)})
    assert st == 303 and h["Location"].endswith("/admin/contas.php")
    con = banco(ambiente)
    assert con.execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id=?", (uid,)).fetchone()[0] == 0
    primeira = pedir(adm, f"{base}/admin/contas.php")[2]
    assert "Conta excluída: excluir@example.com" in primeira, "a mensagem de confirmação aparece uma vez"
    assert "excluir@example.com" not in pedir(adm, f"{base}/admin/contas.php")[2], "e a conta sumiu da lista"
    # a sessão que o aluno tinha deixa de valer na hora
    assert pedir(aluno, f"{base}/conta.php")[0] == 303
    # e ele pode entrar de novo e começar do zero
    novo, *_ = entrar(ambiente, sub="g-sera-excluida", email="excluir@example.com")
    assert "Marcar como concluída" in pedir(novo, f"{base}/aula.php?id=3")[2]


def test_administrador_nao_pode_ser_excluido_por_la(ambiente):
    base = ambiente["base"]
    adm = entrar_admin(ambiente)
    id_admin = banco(ambiente).execute("SELECT id FROM usuarios WHERE email=?", (ambiente["admin_email"],)).fetchone()[0]
    assert pedir(adm, f"{base}/admin/conta-excluir.php?id={id_admin}")[0] == 404
    tok = csrf(pedir(adm, f"{base}/admin/contas.php")[2]) if "_csrf" in pedir(adm, f"{base}/admin/contas.php")[2] else csrf(pedir(adm, f"{base}/admin/assuntos.php")[2])
    assert pedir(adm, f"{base}/admin/conta-excluir.php?id={id_admin}", {"_csrf": tok})[0] == 404
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (id_admin,)).fetchone()[0] == 1
    for ruim in ("abc", "-1", "999999", "1 OR 1=1"):
        assert pedir(adm, f"{base}/admin/conta-excluir.php?id={urllib.parse.quote(ruim)}")[0] == 404
