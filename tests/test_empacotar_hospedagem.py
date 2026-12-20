"""Pacote para hospedagem compartilhada (D44): só o necessário, sem segredo, com o banco limpo e as proteções de pasta."""
from __future__ import annotations

import importlib.util
import re
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("empacotar", ROOT / "scripts" / "empacotar_hospedagem.py")
emp = importlib.util.module_from_spec(spec)
sys.modules["empacotar"] = emp
spec.loader.exec_module(emp)


@pytest.fixture(scope="module")
def pacote(tmp_path_factory):
    out = tmp_path_factory.mktemp("pkg") / "hospedagem"
    info = emp.build(out, "admin@example.com", dominio="estudo.example.com", create_db=False)
    return info


def _nomes(info):
    with zipfile.ZipFile(info["zip"]) as z:
        return z.namelist()


def test_zip_has_only_what_the_site_needs(pacote):
    nomes = _nomes(pacote)
    assert "tutor-enem/public/index.php" in nomes and "tutor-enem/app/config.php" in nomes
    ruins = [n for n in nomes if "/testes/" in n or n.endswith((".cmd", ".log", ".pyc")) or ".bak" in n or "ia-token" in n]
    assert not ruins, ruins


def test_config_local_is_public_mode_without_any_key(pacote):
    with zipfile.ZipFile(pacote["zip"]) as z:
        cfg = z.read("tutor-enem/app/config.local.php").decode("utf-8")
    assert "'aluno_unico'          => false" in cfg and "'forcar_https'         => true" in cfg
    assert "https://estudo.example.com/google-callback.php" in cfg
    assert "'google_client_secret' => ''" in cfg and "'ia_token'             => ''" in cfg and "'smtp_senha'" not in cfg.split("//")[0]


def test_nothing_from_the_local_machine_leaks_into_the_zip(pacote):
    """Nenhum valor secreto do config.local.php ou do deploy/.env deste computador pode aparecer no pacote."""
    segredos = []
    for f in (ROOT / "site" / "app" / "config.local.php", ROOT / "deploy" / ".env"):
        if f.is_file():
            for linha in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                if linha.lstrip().startswith(("//", "#", "*", "/*")):
                    continue
                m = re.search(r"=>\s*'([^']{16,})'|^[A-Z_]+=(\S{16,})$", linha.strip())
                valor = (m.group(1) or m.group(2)) if m else ""
                if valor and "@" not in valor and not valor.startswith(("http", "COLE", "/")) and "apps.googleusercontent" not in valor:
                    segredos.append(valor.encode())
    with zipfile.ZipFile(pacote["zip"]) as z:
        tudo = b"".join(z.read(n) for n in z.namelist() if not n.endswith((".png", ".jpg", ".sqlite")))
    for s in segredos:
        assert s not in tudo


def test_folders_are_protected_and_the_check_page_is_random(pacote):
    nomes = _nomes(pacote)
    for n in ("tutor-enem/.htaccess", "tutor-enem/app/.htaccess", "tutor-enem/database/.htaccess", "tutor-enem/public/.htaccess"):
        assert n in nomes
    assert pacote["verificar"].startswith("verificar-") and len(pacote["verificar"]) > len("verificar-.php") + 8
    with zipfile.ZipFile(pacote["zip"]) as z:
        assert "Require all denied" in z.read("tutor-enem/app/.htaccess").decode()
        assert "Apague este arquivo" in z.read(f"tutor-enem/public/{pacote['verificar']}").decode()


@pytest.mark.skipif(shutil.which("php") is None, reason="precisa do php para criar o banco")
def test_database_is_fresh_with_content_and_one_admin(tmp_path):
    try:
        info = emp.build(tmp_path / "h", "admin@example.com")
    except SystemExit as e:                      # php sem pdo_sqlite neste computador
        pytest.skip(str(e)[:80])
    con = sqlite3.connect(info["banco"])
    assert con.execute("select count(*) from assuntos").fetchone()[0] >= 30
    assert con.execute("select count(*) from usuarios").fetchone()[0] == 1
    assert "senha:" in info["saida_instalador"]


def test_question_images_go_in_a_separate_zip_and_the_list_goes_with_the_site(pacote):
    """D47: as imagens (~55 MB) não entram no zip principal; a lista das questões entra. Sem os arquivos gerados, o pacote sai sem questões."""
    nomes = _nomes(pacote)
    assert not [n for n in nomes if "/assets/questoes/" in n]
    site = ROOT / "site"
    if (site / "database" / "questoes.json").is_file():
        assert "tutor-enem/database/questoes.json" in nomes
    imgs = site / "public" / "assets" / "questoes"
    if imgs.is_dir() and any(imgs.iterdir()):
        with zipfile.ZipFile(pacote["zip_questoes"]) as z:
            ns = z.namelist()
        assert ns and all(n.startswith("tutor-enem/public/assets/questoes/") for n in ns)
    else:
        assert pacote["zip_questoes"] is None
