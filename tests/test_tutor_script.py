"""Script para levantar tudo (tutor.ps1 e os .cmd, D42): confere o que dá para conferir sem subir nada."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "tutor.ps1"
CMDS = ["iniciar-tudo.cmd", "parar-tudo.cmd", "situacao.cmd", "iniciar-automatico.cmd"]


def test_scripts_sao_so_ascii_porque_o_powershell_5_le_arquivo_sem_bom_como_ansi():
    for p in [PS1] + [ROOT / c for c in CMDS]:
        b = p.read_bytes()
        assert not [c for c in b if c > 126 or (c < 32 and c not in (9, 10, 13))], f"{p.name} tem byte fora do ASCII ou de controle"


@pytest.mark.skipif(shutil.which("powershell") is None, reason="sem PowerShell")
def test_tutor_ps1_tem_sintaxe_valida():
    cmd = ("$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$t,[ref]$e);"
           "if($e.Count){$e|ForEach-Object{$_.Message};exit 1}" % str(PS1).replace("'", "''"))
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_script_nunca_mostra_segredos_e_so_para_o_que_ele_mesmo_iniciou():
    src = PS1.read_text(encoding="ascii")
    saidas = [l for l in src.splitlines() if re.match(r"\s*(Dizer|Ok|Aviso|Falha|Write-Host)\b", l)]
    assert saidas
    for l in saidas:
        assert not re.search(r"\$token|\$tokArq|\$e\['(TS_AUTHKEY|TUTOR_AI_TOKEN|DEEPSEEK_API_KEY)'\]|\$env:DEEPSEEK", l), l
    assert "taskkill /PID $id /T /F" in src
    assert not re.search(r"Stop-Process\s+-Name|taskkill\s+/IM|Get-Process\s+(python|php)\b.*Stop", src)     # nunca por nome: pode ser outro programa seu
    assert "data" + chr(92) + "run" in src and "-WindowStyle Hidden" in src


def test_script_cobre_docker_local_situacao_e_inicio_automatico():
    src = PS1.read_text(encoding="ascii")
    bs = chr(92)
    esperados = ["docker compose", "deploy" + bs + "docker-compose.yml", "'up', '-d'", "--build", "tailscale status --json", "login" + bs + ".tailscale" + bs + ".com",
                 "scripts" + bs + "serve_ai.py", "scripts" + bs + "serve.py", "site" + bs + "roteador.php", "TUTOR_SITE_URL", "TUTOR_APP_URL", "TUTOR_IA_URL",
                 "schtasks /Create", "ONLOGON", "Docker Desktop.exe", "ValidateSet('iniciar', 'parar', 'situacao', 'logs', 'automatico')"]
    for must in esperados:
        assert must in src, must


def test_atalhos_cmd_chamam_o_script_com_a_politica_de_execucao_so_daquela_chamada():
    for c in CMDS:
        t = (ROOT / c).read_text(encoding="ascii")
        assert 'powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tutor.ps1"' in t and "pause" in t, c
    assert "iniciar %*" in (ROOT / "iniciar-tudo.cmd").read_text() and "parar %*" in (ROOT / "parar-tudo.cmd").read_text()


def test_registros_e_pids_ficam_fora_do_git_e_scripts_do_windows_usam_crlf():
    assert "data/run/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    ga = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "*.cmd text eol=crlf" in ga and "*.ps1 text eol=crlf" in ga
