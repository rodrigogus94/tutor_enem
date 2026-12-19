"""site/iniciar-publico.cmd: sobe o site em modo público, com banco separado e cookie Secure, e encerra só o seu servidor.

Roda o .cmd de verdade (Windows), numa cópia temporária da pasta `site`, com um "tailscale" de mentira no PATH.
O que NÃO é verificado aqui: o Tailscale real (Funnel, MagicDNS, certificados).
"""
from __future__ import annotations

import os
import shutil
import socket
import sqlite3
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

pytestmark = pytest.mark.skipif(os.name != "nt" or shutil.which("php") is None or not (SITE / "iniciar-publico.cmd").exists(),
                                reason="script do Windows; precisa de PHP")

STUB = """@echo off
if "%1"=="status" goto status
if "%1"=="funnel" goto funnel
exit /b 2
:status
echo {"Self":{"DNSName":"meu-pc.exemplo.ts.net."}}
exit /b 0
:funnel
echo %*>>"%STUB_LOG%"
ping -n 9 127.0.0.1 >nul
exit /b 0
"""


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _responde(porta: int) -> bool:
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{porta}/index.php", timeout=1).read()
        return True
    except Exception:
        return False


@pytest.fixture()
def copia(tmp_path):
    destino = tmp_path / "site"
    shutil.copytree(SITE, destino, ignore=shutil.ignore_patterns("tutor.sqlite*", "teste-publico.sqlite*", "outbox", "*.bak*", "config.local.php", "testes", "__pycache__"))
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "tailscale.cmd").write_text(STUB.replace("\n", "\r\n"), encoding="ascii")
    return destino, stub, tmp_path / "funnel.log"


def test_sobe_em_modo_publico_com_banco_separado_e_encerra_so_o_seu_servidor(copia):
    site, stub, log = copia
    porta = _porta_livre()
    env = {**os.environ, "PATH": f"{stub};{os.environ['PATH']}", "STUB_LOG": str(log),
           "TUTOR_GOOGLE_CLIENT_ID": "id-de-teste", "TUTOR_GOOGLE_CLIENT_SECRET": "segredo-de-teste"}
    proc = subprocess.Popen(["cmd", "/c", str(site / "iniciar-publico.cmd"), str(porta)], cwd=site, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="cp850", errors="replace")
    try:
        for _ in range(100):
            if _responde(porta):
                break
            time.sleep(0.2)
        else:
            proc.kill()
            pytest.fail("o site não subiu: " + (proc.stdout.read() if proc.stdout else ""))

        base = f"http://127.0.0.1:{porta}"
        # modo público: sem plano do app local, sem "Estudo neste computador"
        painel = urllib.request.urlopen(base + "/painel.php", timeout=5).read().decode("utf-8")
        assert "Plano de estudo" not in painel and "Estudo neste computador" not in painel
        # o cookie de sessão sai com Secure (o PHP vê http atrás do túnel, mas a pessoa usa https)
        r = urllib.request.urlopen(base + "/admin/login.php", timeout=5)
        cookie = r.headers.get("Set-Cookie", "")
        assert "tutor_sessao" in cookie and "secure" in cookie.lower() and "httponly" in cookie.lower(), cookie
        # o retorno do Google aponta para o endereço público do Tailscale
        class SemRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        try:
            urllib.request.build_opener(SemRedirect).open(base + "/google-entrar.php", timeout=5)
            pytest.fail("deveria redirecionar para o Google")
        except urllib.error.HTTPError as e:
            assert e.code == 303 and "redirect_uri=https%3A%2F%2Fmeu-pc.exemplo.ts.net%2Fgoogle-callback.php" in e.headers["Location"]
    finally:
        saida, _ = proc.communicate(timeout=60)
    assert "https://meu-pc.exemplo.ts.net/" in saida and "google-callback.php" in saida, saida
    assert "ANOTE a senha" in saida, "primeira execução mostra a senha do administrador"
    assert log.read_text().strip() == f"funnel {porta}", "o script publica exatamente a porta local do site"
    # o banco de teste é outro arquivo: o banco pessoal não foi tocado nem criado
    assert (site / "database" / "teste-publico.sqlite").exists() and not (site / "database" / "tutor.sqlite").exists()
    con = sqlite3.connect(site / "database" / "teste-publico.sqlite")
    assert con.execute("SELECT COUNT(*) FROM aulas").fetchone()[0] == 72
    time.sleep(0.5)
    assert not _responde(porta), "ao terminar, o servidor desta porta é encerrado"


def test_sem_tailscale_o_script_para_com_mensagem_clara(copia):
    site, stub, _ = copia
    env = {**os.environ}
    # PATH só com o essencial do Windows e o PHP, sem o stub
    php = os.path.dirname(shutil.which("php"))
    env["PATH"] = f"{php};{os.environ.get('SystemRoot', 'C:/Windows')}/System32;{os.environ.get('SystemRoot', 'C:/Windows')}/System32/WindowsPowerShell/v1.0"
    r = subprocess.run(["cmd", "/c", str(site / "iniciar-publico.cmd"), str(_porta_livre())], cwd=site, env=env, capture_output=True,
                       text=True, encoding="cp850", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    assert r.returncode == 1 and "Tailscale nao encontrado" in r.stdout
    assert not (site / "database" / "teste-publico.sqlite").exists(), "nada é criado antes de checar os pré-requisitos"


def test_porta_publica_diferente_muda_o_endereco_e_o_comando(copia):
    """Quando a 443 já serve outro projeto: o mesmo nome, outra porta pública (8443)."""
    site, stub, log = copia
    porta = _porta_livre()
    env = {**os.environ, "PATH": f"{stub};{os.environ['PATH']}", "STUB_LOG": str(log)}
    r = subprocess.run(["cmd", "/c", str(site / "iniciar-publico.cmd"), str(porta), "8443"], cwd=site, env=env, capture_output=True,
                       text=True, encoding="cp850", errors="replace", stdin=subprocess.DEVNULL, timeout=90)
    assert "https://meu-pc.exemplo.ts.net:8443/" in r.stdout and "https://meu-pc.exemplo.ts.net:8443/google-callback.php" in r.stdout, r.stdout
    assert log.read_text().strip() == f"funnel --https=8443 {porta}"
    assert not _responde(porta)


def test_porta_publica_invalida_e_recusada(copia):
    site, stub, log = copia
    env = {**os.environ, "PATH": f"{stub};{os.environ['PATH']}", "STUB_LOG": str(log)}
    r = subprocess.run(["cmd", "/c", str(site / "iniciar-publico.cmd"), "8091", "8080"], cwd=site, env=env, capture_output=True,
                       text=True, encoding="cp850", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    assert r.returncode == 1 and "443, 8443 ou 10000" in r.stdout
    assert not log.exists() and not (site / "database" / "teste-publico.sqlite").exists()
