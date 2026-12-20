"""Site de aulas (PHP, pasta `site/`): sintaxe, instalador e páginas principais com o servidor embutido do PHP.

Pula tudo se não houver `php` no PATH. O teste completo de CRUD e segurança do admin é o script
`site/testes/teste-crud.sh` (precisa de bash e curl).
"""
from __future__ import annotations

import datetime
import http.cookiejar
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PHP = shutil.which("php")

pytestmark = pytest.mark.skipif(PHP is None or not (SITE / "database" / "semente.json").exists(),
                                reason="PHP ou a semente do site não estão disponíveis")


def _php_args() -> list[str]:
    """Liga o SQLite no PHP só se ele ainda não estiver ligado (no Windows costuma estar desligado)."""
    mods = subprocess.run([PHP, "-m"], capture_output=True, text=True, encoding="utf-8").stdout.lower()
    args = []
    for ext in ("pdo_sqlite", "sqlite3", "mbstring"):
        if ext not in mods:
            args += ["-d", f"extension={ext}"]
    return args


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def instalado(tmp_path_factory):
    db = tmp_path_factory.mktemp("site") / "teste.sqlite"
    r = subprocess.run([PHP, *_php_args(), str(SITE / "database" / "instalar.php"), f"--db={db}"],
                       capture_output=True, text=True, encoding="utf-8", cwd=SITE)
    assert r.returncode == 0, r.stderr + r.stdout
    senha = re.search(r"senha:\s+(\S+)", r.stdout)
    assert senha, r.stdout
    return db, r.stdout


DIA_PLANO = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()


@pytest.fixture(scope="module")
def banco_do_app(tmp_path_factory):
    """Banco mínimo do app de questões (só as tabelas que o site lê), com um plano e um provão."""
    import sqlite3
    arq = tmp_path_factory.mktemp("app") / "tutor.db"
    con = sqlite3.connect(arq)
    con.executescript("""
        CREATE TABLE skills (id INTEGER PRIMARY KEY, codigo TEXT, descricao TEXT);
        CREATE TABLE study_plan (id INTEGER PRIMARY KEY, data TEXT, skill_id INTEGER, tipo TEXT, duracao_min INTEGER, quantidade INTEGER, feito INTEGER DEFAULT 0);
        CREATE TABLE mock_exams (id INTEGER PRIMARY KEY, modo TEXT, data TEXT, ano INTEGER, fim TEXT, nota_por_area TEXT);
        CREATE TABLE attempts (id INTEGER PRIMARY KEY, criado_em TEXT, acertou INTEGER);
        CREATE TABLE student_skill (skill_id INTEGER);
    """)
    con.execute("INSERT INTO skills VALUES (1, 'H3', 'Resolver situação-problema <script>alert(1)</script>')")
    con.execute("INSERT INTO skills VALUES (2, 'H9' || char(13) || char(10) || 'END:VEVENT' || char(13) || char(10) || 'X-HACK:1', 'Hostil')")
    for sid, tipo, q, m in ((1, "explicacao", 1, 5), (1, "reforco", 3, 9), (2, "reforco", 2, 6)):
        con.execute("INSERT INTO study_plan (data, skill_id, tipo, duracao_min, quantidade) VALUES (?,?,?,?,?)", (DIA_PLANO, sid, tipo, m, q))
    con.execute("INSERT INTO study_plan (data, skill_id, tipo, duracao_min, quantidade) VALUES (?,NULL,'revisao',0,4)", (DIA_PLANO,))
    con.execute("INSERT INTO mock_exams VALUES (1,'diagnostico',?,NULL,'x','{\"MT\": {\"acertos\": 5, \"questoes\": 12, \"em_branco\": 2, \"nota_pct\": 41.7}}')",
                (datetime.date.today().isoformat(),))
    con.commit()
    con.close()
    return arq


@pytest.fixture(scope="module")
def servidor(instalado, banco_do_app):
    db, _ = instalado
    port = _free_port()
    env = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", "TUTOR_APP_DB": str(banco_do_app)}
    proc = subprocess.Popen([PHP, *_php_args(), "-S", f"127.0.0.1:{port}", "-t", str(SITE / "public"),
                             str(SITE / "roteador.php")],
                            cwd=SITE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(base + "/index.php", timeout=1).read()
            break
        except Exception:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("o servidor PHP não subiu")
    yield base
    proc.terminate()
    proc.wait(timeout=5)


def _get(url: str, opener=None):
    try:
        resp = (opener or urllib.request.build_opener()).open(url, timeout=5)
        return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def test_sintaxe_de_todos_os_arquivos_php():
    arquivos = [p for pasta in ("app", "public", "database") for p in (SITE / pasta).rglob("*.php")]
    assert len(arquivos) > 20
    for arq in arquivos:
        r = subprocess.run([PHP, *_php_args(), "-l", str(arq)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, f"{arq}: {r.stdout}{r.stderr}"


def test_instalador_carrega_a_semente(instalado):
    db, saida = instalado
    assert "Áreas: 5" in saida and "Aulas: 72" in saida
    import sqlite3
    con = sqlite3.connect(db)
    q = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    assert q("SELECT COUNT(*) FROM aulas") == 72
    assert q("SELECT COUNT(*) FROM aulas a JOIN assuntos s ON s.id = a.assunto_id WHERE a.area_id <> s.area_id") == 0
    assert q("SELECT COUNT(*) FROM aulas WHERE revisada = 1") == 42, "os 42 primeiros vídeos foram revisados pelo Rodrigo em 18/12/2026"
    assert q("SELECT COUNT(*) FROM aulas WHERE revisada = 0") == 30, "os 30 vídeos novos ainda não foram revisados"
    assert q("SELECT COUNT(*) FROM assuntos") == 36 and q("SELECT COUNT(*) FROM assuntos WHERE length(texto) > 600") == 36
    assert q("SELECT COUNT(*) FROM (SELECT youtube_id FROM aulas GROUP BY youtube_id HAVING COUNT(*) > 1)") == 0
    assert q("SELECT COUNT(*) FROM usuarios WHERE papel = 'admin'") == 1
    con.close()


def test_instalador_nao_sobrescreve_banco_existente(instalado):
    db, _ = instalado
    r = subprocess.run([PHP, *_php_args(), str(SITE / "database" / "instalar.php"), f"--db={db}"],
                       capture_output=True, text=True, encoding="utf-8", cwd=SITE)
    assert r.returncode == 2


@pytest.mark.parametrize("caminho", ["/index.php", "/biblioteca.php", "/biblioteca.php?area=matematica",
                                     "/biblioteca.php?assunto=1", "/painel.php", "/aula.php?id=1", "/admin/login.php"])
def test_paginas_respondem(servidor, caminho):
    status, html = _get(servidor + caminho)
    assert status == 200
    assert "fictíci" not in html.lower(), "sem dados fictícios"


def test_aula_mostra_video_no_assunto_e_esconde_o_estado_da_revisao_do_aluno(servidor):
    _, html = _get(servidor + "/aula.php?id=1")
    assert "youtube-nocookie.com/embed/" in html
    assert "Revisada" not in html and "ainda não revisado" not in html          # o estado da revisão só aparece para o administrador
    assert "Habilidades da Matriz" in html


def test_menu_lateral_leva_de_volta_a_pagina_inicial(servidor):
    _, html = _get(servidor + "/painel.php")
    lateral = html[html.index('class="app__lateral"'):html.index("</nav>", html.index('class="app__lateral"'))]
    assert lateral.index("Página inicial") < lateral.index("Painel") and 'href="' in lateral
    assert re.search(r'<a href="[^"]*index\.php">Página inicial</a>', lateral)


def test_ids_invalidos_dao_404(servidor):
    for q in ("id=99999", "id=abc", "id=1%20OR%201=1", "id=-1"):
        assert _get(f"{servidor}/aula.php?{q}")[0] == 404


def test_cabecalhos_de_seguranca(servidor):
    resp = urllib.request.urlopen(servidor + "/index.php", timeout=5)
    assert "frame-src https://www.youtube-nocookie.com" in resp.headers["Content-Security-Policy"]
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers.get("Set-Cookie") is None, "visitante anônimo não ganha cookie"


def test_admin_exige_login(servidor):
    class SemRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener(SemRedirect)
    for caminho in ("/admin/aulas.php", "/admin/assuntos.php", "/admin/aula-form.php", "/admin/assunto-form.php"):
        assert _get(servidor + caminho, op)[0] == 303


def test_progresso_exige_csrf_e_grava(servidor, instalado):
    db, _ = instalado
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    _, html = _get(servidor + "/aula.php?id=1", op)
    token = re.search(r'name="_csrf" value="([^"]+)"', html)
    assert token, "a página da aula precisa trazer o token CSRF"

    def post(dados):
        corpo = urllib.parse.urlencode(dados).encode()
        try:
            return op.open(urllib.request.Request(servidor + "/progresso.php", data=corpo), timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code

    assert post({"aula_id": "1", "status": "concluida"}) == 403
    assert post({"_csrf": token.group(1), "aula_id": "1", "status": "hackeado"}) == 400
    import sqlite3
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM progresso").fetchone()[0] == 0
    assert post({"_csrf": token.group(1), "aula_id": "1", "status": "concluida"}) == 200   # segue o redirecionamento
    assert con.execute("SELECT status FROM progresso WHERE aula_id = 1").fetchone()[0] == "concluida"
    con.close()


@pytest.mark.parametrize("coluna", ["ordem", "titulo", "assunto", "area", "min"])
@pytest.mark.parametrize("sentido", ["asc", "desc"])
def test_biblioteca_ordena_por_todas_as_colunas(servidor, coluna, sentido):
    """Regressão: ordenar por Duração dava erro 500."""
    status, html = _get(f"{servidor}/biblioteca.php?ordem={coluna}&dir={sentido}")
    assert status == 200 and "10 de 72 aulas" in html


@pytest.mark.parametrize("busca", ["funcao", "FUNÇÃO", "Função", "cinematica", "CINEMÁTICA", "redacao", "interpretacao"])
def test_busca_ignora_acento_e_maiuscula(servidor, busca):
    status, html = _get(f"{servidor}/biblioteca.php?q={urllib.parse.quote(busca)}")
    assert status == 200 and "Nenhuma aula encontrada" not in html


def test_busca_sem_resultado_mostra_uma_mensagem_so(servidor):
    _, html = _get(servidor + "/biblioteca.php?q=zzzzzz")
    assert html.count("Nenhuma aula encontrada") == 1


def test_filtro_invalido_avisa(servidor):
    assert "não existe" in _get(servidor + "/biblioteca.php?area=xyz")[1]
    assert "não existe" in _get(servidor + "/biblioteca.php?assunto=999")[1]


def test_botao_de_praticar_vale_para_as_quatro_areas_e_nao_para_a_redacao(servidor, instalado):
    """D46: antes só Matemática tinha o botão; agora cada assunto das quatro áreas com questões leva ao app só com as habilidades dele."""
    import sqlite3
    con = sqlite3.connect(instalado[0])
    por_area = {slug: con.execute("SELECT a.id FROM aulas a JOIN areas ar ON ar.id=a.area_id WHERE ar.slug=? LIMIT 1", (slug,)).fetchone()
                for slug in ("matematica", "natureza", "humanas", "linguagens", "redacao")}
    con.close()
    esperado = {"matematica": "habilidades=MT-H", "natureza": "habilidades=CN-H", "humanas": "habilidades=CH-H", "linguagens": "habilidades=LC-H"}
    for slug, marca in esperado.items():
        html = _get(f"{servidor}/aula.php?id={por_area[slug][0]}")[1]
        assert "Responder 5 questões sobre este assunto" in html and marca in html, slug
    assert "aula__fixar" not in _get(f"{servidor}/aula.php?id={por_area['redacao'][0]}")[1]


def test_painel_usa_rotulos_em_portugues(servidor):
    html = _get(servidor + "/painel.php")[1]
    assert "diagnostico" not in html and "1 questões" not in html


def test_cabecalhos_nao_anunciam_php_e_bloqueiam_indexacao_do_painel(servidor):
    r = urllib.request.urlopen(servidor + "/painel.php", timeout=5)
    assert r.headers.get("X-Powered-By") is None
    assert "noindex" in r.headers["X-Robots-Tag"]
    home = urllib.request.urlopen(servidor + "/index.php", timeout=5)
    assert home.headers.get("X-Robots-Tag") is None
    assert 'name="description"' in home.read().decode("utf-8")


def test_login_bloqueado_responde_429_com_retry_after(servidor):
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    status = None
    for _ in range(7):
        html = _get(servidor + "/admin/login.php", op)[1]
        token = re.search(r'name="_csrf" value="([^"]+)"', html).group(1)
        corpo = urllib.parse.urlencode({"_csrf": token, "email": "bloqueio@teste.local", "senha": "errada"}).encode()
        try:
            op.open(urllib.request.Request(servidor + "/admin/login.php", data=corpo), timeout=5)
        except urllib.error.HTTPError as e:
            status, retry = e.code, e.headers.get("Retry-After")
            if status == 429:
                break
    assert status == 429 and retry and int(retry) > 0


def test_endereco_inexistente_da_404_em_portugues(servidor):
    for caminho in ("/qualquer-coisa", "/nao-existe.php", "/admin/nada"):
        status, html = _get(servidor + caminho)
        assert status == 404 and "Página não encontrada" in html, caminho
        assert "Not Found" not in html
    assert _get(servidor + "/")[0] == 200
    assert _get(servidor + "/assets/css/app.css")[0] == 200


def test_titulo_ordena_sem_considerar_acento(servidor):
    """Regressão: "Área e perímetro..." ia para o fim da lista por causa do acento."""
    ultima = _get(servidor + "/biblioteca.php?ordem=titulo&dir=asc&pagina=5")[1]
    assert "Área e perímetro" not in ultima and "Áreas de figuras" not in ultima
    primeira = _get(servidor + "/biblioteca.php?ordem=titulo&dir=asc&pagina=1")[1]
    assert "Área e perímetro" in primeira


def test_paginas_nao_publicas_tem_meta_noindex_e_a_home_nao(servidor):
    assert 'content="noindex, nofollow"' in _get(servidor + "/admin/login.php")[1]
    assert 'content="noindex, nofollow"' in _get(servidor + "/painel.php")[1]
    assert "noindex" not in _get(servidor + "/index.php")[1]


def test_aula_tem_atalho_para_pular_o_video(servidor):
    html = _get(servidor + "/aula.php?id=1")[1]
    assert 'href="#acoes-aula"' in html and 'id="acoes-aula"' in html



def test_painel_explica_que_o_plano_e_o_gravado(servidor):
    assert "plano <strong>gravado</strong>" in _get(servidor + "/painel.php")[1]


def test_calendario_mostra_o_plano_do_app_agrupado_por_habilidade(servidor):
    mes = DIA_PLANO[:7]
    status, html = _get(f"{servidor}/calendario.php?mes={mes}&dia={DIA_PLANO}")
    assert status == 200
    assert "H3 · 4 q" in html and "explicação (1 questão) + reforço (3 questões)" in html
    assert "Revisão do caderno de erros" in html
    assert "Adicionar ao Google Agenda" in html and 'rel="noopener noreferrer"' in html
    assert "calendar.google.com/calendar/render?action=TEMPLATE" in html
    assert "<script>alert(1)</script>" not in html, "texto do banco do app tem de sair escapado"


@pytest.mark.parametrize("params", ["mes=abc", "mes=2026-13", "dia=2026-02-30", "dia=lixo&mes=2026-12", "mes=1999-01"])
def test_calendario_com_parametros_invalidos_nao_quebra(servidor, params):
    status, html = _get(f"{servidor}/calendario.php?{params}")
    assert status == 200 and "<table" in html


def test_calendario_mostra_o_provao_do_dia(servidor):
    hoje = datetime.date.today().isoformat()
    _, html = _get(f"{servidor}/calendario.php?mes={hoje[:7]}&dia={hoje}")
    assert "Diagnóstico" in html and "5 de 12 acertos (2 em branco)" in html


def test_ics_valido_e_a_prova_de_injecao(servidor):
    resp = urllib.request.urlopen(f"{servidor}/calendario-ics.php?dia={DIA_PLANO}", timeout=5)
    assert resp.headers["Content-Type"].startswith("text/calendar")
    assert "attachment" in resp.headers["Content-Disposition"]
    texto = resp.read().decode("utf-8")
    crlf = chr(13) + chr(10)
    assert texto.startswith("BEGIN:VCALENDAR" + crlf) and texto.endswith("END:VCALENDAR" + crlf)
    linhas = texto.replace(chr(13) + chr(10) + " ", "").split(chr(13) + chr(10))   # desdobra as linhas dobradas
    assert linhas.count("BEGIN:VEVENT") == linhas.count("END:VEVENT") == 1
    assert f"DTSTART;VALUE=DATE:{DIA_PLANO.replace('-', '')}" in texto
    assert all(len(linha.encode("utf-8")) <= 75 for linha in texto.split(crlf)), "linhas dobradas em 75 bytes"
    assert chr(10) not in texto.replace(crlf, ""), "só CRLF"
    # o código de habilidade hostil (com quebra de linha e END:VEVENT) não pode virar campo novo
    assert not any(l.startswith("X-HACK") for l in linhas), "o texto hostil não pode virar um campo do .ics"
    assert any(l.startswith("DESCRIPTION:") and "X-HACK" in l for l in linhas), "ele fica só dentro da descrição, escapado"


def test_ics_sem_plano_ou_com_data_ruim(servidor):
    assert _get(f"{servidor}/calendario-ics.php?dia=xx")[0] == 400
    assert _get(f"{servidor}/calendario-ics.php?dia=2020-01-01")[0] == 404
    assert urllib.request.urlopen(f"{servidor}/calendario-ics.php", timeout=5).status == 200   # de hoje em diante


def test_menu_tem_calendario(servidor):
    assert "Calendário" in _get(servidor + "/painel.php")[1]


# ------------------------------------------------------------------ prática de questões (D46)
def test_pagina_de_questoes_e_item_no_menu(servidor):
    _, html = _get(servidor + "/questoes.php")
    assert 'name="areas[]"' in html and all(f'value="{s}"' in html for s in ("MT", "LC", "CN", "CH"))
    assert "Por assunto" in html and "habilidades=MT-H3%2CMT-H4" in html and "n=5" in html
    assert 'href="http://127.0.0.1:8000/?habilidades=' in html                      # abre o app local
    lateral = html[html.index('class="app__lateral"'):html.index("</nav>", html.index('class="app__lateral"'))]
    assert 'href="/questoes.php"' in lateral and ">Questões<" in lateral
    assert "form-action" not in html and 'action="http://' not in html               # o formulário envia só para o próprio site; o JS leva ao app
    assert "data-ir-app=" in html


def test_pagina_de_questoes_sem_js_mostra_o_link_para_o_app_com_as_areas_escolhidas(servidor):
    _, html = _get(servidor + "/questoes.php?areas%5B%5D=MT&areas%5B%5D=CN&n=10")
    assert "Áreas escolhidas: Matemática, Ciências da Natureza" in html
    assert re.search(r'href="http://127\.0\.0\.1:8000/\?areas=MT%2CCN&amp;n=10&amp;voltar=%2Fquestoes\.php', html)
    _, lixo = _get(servidor + "/questoes.php?areas%5B%5D=XX&n=999")
    assert "Áreas escolhidas" not in lixo and 'value="10" selected' in lixo           # área inválida ignorada; quantidade fora da lista volta ao padrão


def test_aula_oferece_cinco_questoes_do_assunto_ou_a_proxima_aula(servidor):
    _, html = _get(servidor + "/aula.php?id=1")
    assert 'class="aula__fixar"' in html and "Responder 5 questões sobre este assunto" in html
    link = re.search(r'href="(http://127\.0\.0\.1:8000/\?habilidades=[^"]+)"', html).group(1).replace("&amp;", "&")
    assert "habilidades=MT-H" in link and "n=5" in link and "voltar=%2Faula.php%3Fid%3D1" in link and "titulo=" in link
    assert "Pratique com questões no app" not in html                                  # o aviso antigo ("só Matemática") saiu
    assert "Continuar assistindo" in html and re.search(r"proxima=%2Faula\.php%3Fid%3D\d+", link)
