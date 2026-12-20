"""Texto de apoio dos assuntos e atualização do conteúdo de um banco que já existe.

Cobre: todo assunto tem texto e aparece na aula; o texto nunca injeta HTML; o painel de administração edita o texto
(com limite); e `atualizar-conteudo.php` acrescenta o que falta sem apagar contas, progresso nem o que foi editado.
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import re
import shutil
import socket
import sqlite3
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


def _rodar(script: str, *args: str):
    return subprocess.run([PHP, *_php_args(), str(SITE / "database" / script), *args],
                          capture_output=True, text=True, encoding="utf-8", cwd=SITE)


class SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _cliente():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), SemRedirect)


def _pedir(op, url, dados=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    try:
        r = op.open(urllib.request.Request(url, data=corpo), timeout=8)
        return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def _csrf(html: str) -> str:
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    db = tmp_path_factory.mktemp("conteudo") / "c.sqlite"
    r = _rodar("instalar.php", f"--db={db}", "--email=chefe@example.com")
    assert r.returncode == 0, r.stderr + r.stdout
    senha = re.search(r"senha:\s+(\S+)", r.stdout).group(1)
    porta = _free_port()
    base = f"http://127.0.0.1:{porta}"
    env = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", "TUTOR_ALUNO_UNICO": "0"}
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
    yield {"base": base, "db": db, "senha": senha}
    proc.terminate()
    proc.wait(timeout=5)


def _admin(site):
    op = _cliente()
    tok = _csrf(_pedir(op, site["base"] + "/admin/login.php")[2])
    st, _, _ = _pedir(op, site["base"] + "/admin/login.php", {"_csrf": tok, "email": "chefe@example.com", "senha": site["senha"]})
    assert st == 303
    return op


def _salvar_assunto(site, op, assunto_id: int, **mudancas):
    con = sqlite3.connect(site["db"])
    con.row_factory = sqlite3.Row
    a = dict(con.execute("SELECT * FROM assuntos WHERE id = ?", (assunto_id,)).fetchone())
    con.close()
    url = f"{site['base']}/admin/assunto-form.php?id={assunto_id}"
    tok = _csrf(_pedir(op, url)[2])
    dados = {"_csrf": tok, "nome": a["nome"], "area_id": a["area_id"], "slug": a["slug"],
             "descricao": a["descricao"] or "", "texto": a["texto"] or "", "ordem": a["ordem"], **mudancas}
    return _pedir(op, url, dados)


def test_todo_assunto_tem_texto_na_semente_e_na_aula(site):
    con = sqlite3.connect(site["db"])
    ids = [r[0] for r in con.execute("SELECT MIN(id) FROM aulas GROUP BY assunto_id")]
    con.close()
    assert len(ids) == 36
    op = _cliente()
    for aula_id in ids:
        st, _, html = _pedir(op, f"{site['base']}/aula.php?id={aula_id}")
        assert st == 200
        assert 'class="texto-apoio"' in html, f"aula {aula_id} sem texto de apoio"
        assert "ainda não foi revisado por um professor" in html


def test_aula_mostra_cada_parte_do_texto_formatada(site):
    st, _, html = _pedir(_cliente(), f"{site['base']}/aula.php?id=1")
    corpo = html.split('class="texto-apoio"')[1].split("</div>")[0]
    assert "<h3>" in corpo and "<ul>" in corpo and "<strong>" in corpo and "<p>" in corpo
    assert "##" not in corpo and "**" not in corpo, "marcas do texto não podem vazar para a tela"


def test_texto_nao_injeta_html_e_aceita_a_formatacao_basica(site):
    op = _admin(site)
    perigoso = ("## Título <b>x</b>\n\nParágrafo com <script>alert(1)</script> e **negrito** e *itálico*.\n\n"
                "- item <img src=x onerror=alert(2)>\n- outro\n\n1. primeiro\n2. segundo\n\n> destaque <a href=\"javascript:alert(3)\">x</a>")
    st, h, corpo = _salvar_assunto(site, op, 1, texto=perigoso)
    assert st == 303, corpo
    html = _pedir(_cliente(), f"{site['base']}/aula.php?id=1")[2]
    bloco = html.split('class="texto-apoio"')[1].split("</div>")[0]
    assert "<script>" not in bloco and "<img" not in bloco and "<a href" not in bloco and "<b>" not in bloco
    assert "&lt;script&gt;" in bloco and "&lt;img" in bloco
    assert "<strong>negrito</strong>" in bloco and "<em>itálico</em>" in bloco
    assert "<ol>" in bloco and 'class="destaque"' in bloco and bloco.count("<li>") == 4


def test_admin_recusa_texto_grande_demais_e_mantem_o_anterior(site):
    op = _admin(site)
    antes = sqlite3.connect(site["db"]).execute("SELECT texto FROM assuntos WHERE id = 2").fetchone()[0]
    st, _, corpo = _salvar_assunto(site, op, 2, texto="a" * 9001)
    assert st == 200 and "até 9000 caracteres" in corpo
    assert sqlite3.connect(site["db"]).execute("SELECT texto FROM assuntos WHERE id = 2").fetchone()[0] == antes


def test_admin_pode_apagar_o_texto_e_a_aula_segue_sem_a_secao(site):
    op = _admin(site)
    st, _, _ = _salvar_assunto(site, op, 3, texto="")
    assert st == 303
    aula = sqlite3.connect(site["db"]).execute("SELECT id FROM aulas WHERE assunto_id = 3 LIMIT 1").fetchone()[0]
    st, _, html = _pedir(_cliente(), f"{site['base']}/aula.php?id={aula}")
    assert st == 200 and 'class="texto-apoio"' not in html and "Sobre o assunto" in html


# ----------------------------------------------------------- atualizar-conteudo.php

@pytest.fixture()
def banco_antigo(tmp_path):
    """Um banco como o do Rodrigo antes desta atualização: só os 21 primeiros assuntos, sem texto, e com uma conta."""
    semente = json.loads((SITE / "database" / "semente.json").read_text(encoding="utf-8"))
    ficam = semente["assuntos"][:21]
    chaves = {(a["area"], a["slug"]) for a in ficam}
    semente["assuntos"] = [{**a, "texto": None} for a in ficam]
    semente["aulas"] = [a for a in semente["aulas"] if (a["area"], a["assunto"]) in chaves]
    arq = tmp_path / "semente-antiga.json"
    arq.write_text(json.dumps(semente, ensure_ascii=False), encoding="utf-8")
    db = tmp_path / "antigo.sqlite"
    r = _rodar("instalar.php", f"--db={db}", f"--semente={arq}")
    assert r.returncode == 0, r.stderr + r.stdout
    con = sqlite3.connect(db)
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, email_verificado) VALUES ('Ana', 'ana@example.com', 'x', 'aluno', 1, 1, 0)")
    uid = con.execute("SELECT id FROM usuarios WHERE email = 'ana@example.com'").fetchone()[0]
    con.execute("INSERT INTO progresso (usuario_id, aula_id, status, atualizado_em) VALUES (?, 1, 'concluida', 1)", (uid,))
    con.commit()
    con.close()
    return db


def _q(db, sql):
    con = sqlite3.connect(db)
    try:
        return con.execute(sql).fetchone()[0]
    finally:
        con.close()


def test_atualizar_pede_a_migracao_se_falta_a_coluna(tmp_path):
    db = tmp_path / "sem-coluna.sqlite"
    assert _rodar("instalar.php", f"--db={db}").returncode == 0
    con = sqlite3.connect(db)
    con.execute("ALTER TABLE assuntos DROP COLUMN texto")
    con.commit()
    con.close()
    r = _rodar("atualizar-conteudo.php", f"--db={db}")
    assert r.returncode == 1 and "migrar.php" in r.stderr
    assert _rodar("migrar.php", f"--db={db}").returncode == 0
    assert _rodar("atualizar-conteudo.php", f"--db={db}").returncode == 0


def test_atualizar_acrescenta_o_que_falta_sem_apagar_contas_nem_progresso(banco_antigo):
    db = banco_antigo
    assert _q(db, "SELECT COUNT(*) FROM assuntos") == 21 and _q(db, "SELECT COUNT(*) FROM aulas") == 42
    simulado = _rodar("atualizar-conteudo.php", f"--db={db}", "--simular")
    assert simulado.returncode == 0 and "SIMULAÇÃO" in simulado.stdout and "assuntos novos:          15" in simulado.stdout
    assert _q(db, "SELECT COUNT(*) FROM assuntos") == 21, "--simular não grava"

    r = _rodar("atualizar-conteudo.php", f"--db={db}")
    assert r.returncode == 0, r.stderr + r.stdout
    assert "aulas novas:             30" in r.stdout and "textos de apoio criados: 21" in r.stdout
    assert _q(db, "SELECT COUNT(*) FROM assuntos") == 36 and _q(db, "SELECT COUNT(*) FROM aulas") == 72
    assert _q(db, "SELECT COUNT(*) FROM assuntos WHERE length(texto) > 600") == 36
    assert _q(db, "SELECT COUNT(*) FROM usuarios WHERE email = 'ana@example.com'") == 1
    assert _q(db, "SELECT COUNT(*) FROM progresso WHERE aula_id = 1 AND status = 'concluida'") == 1
    assert _q(db, "SELECT COUNT(*) FROM aulas WHERE revisada = 0") == 30
    # as habilidades e as competências dos assuntos novos foram ligadas
    assert _q(db, "SELECT COUNT(*) FROM assunto_habilidade ah JOIN assuntos s ON s.id = ah.assunto_id WHERE s.slug = 'exponencial-logaritmo'") == 3
    assert _q(db, "SELECT COUNT(*) FROM assunto_competencia_redacao c JOIN assuntos s ON s.id = c.assunto_id WHERE s.slug = 'coesao-conectivos'") == 1

    de_novo = _rodar("atualizar-conteudo.php", f"--db={db}")
    assert "assuntos novos:          0" in de_novo.stdout and "aulas novas:             0" in de_novo.stdout, "rodar de novo não duplica"
    assert _q(db, "SELECT COUNT(*) FROM aulas") == 72


def test_atualizar_respeita_o_que_foi_editado_no_painel_ate_pedir_para_sobrescrever(banco_antigo):
    db = banco_antigo
    con = sqlite3.connect(db)
    con.execute("UPDATE assuntos SET descricao = 'Descrição escrita no painel.', texto = 'Texto escrito no painel.' WHERE slug = 'probabilidade'")
    con.execute("UPDATE aulas SET publicada = 0 WHERE id = 1")
    con.commit()
    con.close()
    r = _rodar("atualizar-conteudo.php", f"--db={db}")
    assert "foram mantidos" in r.stdout
    assert _q(db, "SELECT descricao FROM assuntos WHERE slug = 'probabilidade'") == "Descrição escrita no painel."
    assert _q(db, "SELECT texto FROM assuntos WHERE slug = 'probabilidade'") == "Texto escrito no painel."
    assert _q(db, "SELECT publicada FROM aulas WHERE id = 1") == 0, "aula existente nunca é alterada"

    r = _rodar("atualizar-conteudo.php", f"--db={db}", "--sobrescrever")
    assert r.returncode == 0 and "assuntos atualizados:    1" in r.stdout
    assert _q(db, "SELECT descricao FROM assuntos WHERE slug = 'probabilidade'") != "Descrição escrita no painel."
    assert _q(db, "SELECT length(texto) FROM assuntos WHERE slug = 'probabilidade'") > 600
    assert _q(db, "SELECT publicada FROM aulas WHERE id = 1") == 0


def test_atualizar_nao_cria_banco_que_nao_existe(tmp_path):
    r = _rodar("atualizar-conteudo.php", f"--db={tmp_path / 'nao-existe.sqlite'}")
    assert r.returncode == 1 and "instalar.php" in r.stderr
    assert not (tmp_path / "nao-existe.sqlite").exists()


def test_texto_fica_abaixo_do_video_na_largura_toda(site):
    """O texto não pode ficar dentro da coluna estreita do vídeo: vem depois da lista de aulas, num bloco próprio."""
    html = _pedir(_cliente(), f"{site['base']}/aula.php?id=1")[2]
    antes_do_texto = html.split('class="aula-texto"')[0]
    assert "</article>" in antes_do_texto and "</aside>" in antes_do_texto and 'class="video' in antes_do_texto
    assert 'class="texto-apoio"' not in antes_do_texto
    assert 'id="t-assunto"' in html.split('class="aula-texto"')[1]


def test_estado_da_revisao_do_video_so_aparece_para_o_administrador(site):
    aluno = _pedir(_cliente(), site["base"] + "/aula.php?id=1")[2]
    assert "Revisada" not in aluno and "ainda não revisado" not in aluno
    admin = _pedir(_admin(site), site["base"] + "/aula.php?id=1")[2]
    assert "Revisada" in admin or "ainda não revisado" in admin


# ------------------------------------------------------------------ prática de questões (D46)
def test_questoes_somem_na_versao_publica(site):
    op = _cliente()
    st, _, html = _pedir(op, site["base"] + "/questoes.php")
    assert st == 200 and "ainda não estão disponíveis neste servidor" in html and 'name="areas[]"' not in html
    _, _, aula = _pedir(op, site["base"] + "/aula.php?id=1")
    assert "aula__fixar" not in aula and "/questoes.php" not in aula
