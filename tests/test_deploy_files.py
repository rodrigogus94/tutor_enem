"""Pacote de hospedagem em contêineres Linux (D38): nada de segredo nas imagens, nomes e portas certos, scripts com fim de linha de Linux."""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"


def _compose() -> dict:
    return yaml.safe_load((DEPLOY / "docker-compose.yml").read_text(encoding="utf-8"))


def test_compose_has_the_three_services_with_the_tutor_enem_name():
    c = _compose()
    assert c["name"] == "tutor-enem" and set(c["services"]) == {"ts", "site", "ia"}
    ts = c["services"]["ts"]
    assert ts["hostname"] == "tutor-enem" and ts["environment"]["TS_HOSTNAME"] == "tutor-enem"       # é o nome que aparece no endereço
    assert ts["environment"]["TS_USERSPACE"] == "true" and "ts-state" in str(ts["volumes"])
    assert "serve-${TUTOR_ACESSO:-publico}.json" in ts["environment"]["TS_SERVE_CONFIG"]


def test_only_the_site_is_reachable_and_only_from_this_machine():
    c = _compose()["services"]
    assert "ports" not in c["ia"] and "ports" not in c["ts"], "o serviço de IA e o Tailscale não publicam porta no computador"
    assert all(p.startswith("127.0.0.1:") for p in c["site"]["ports"]), c["site"]["ports"]
    assert c["site"]["environment"]["TUTOR_IA_URL"] == "http://ia:8788"
    assert c["site"]["environment"]["TUTOR_ALUNO_UNICO"] == "0"


def test_secrets_come_from_the_env_file_never_from_the_compose_or_the_images():
    text = (DEPLOY / "docker-compose.yml").read_text(encoding="utf-8")
    assert "tskey-" not in text and not re.search(r"sk-[A-Za-z0-9]{10,}", text)
    for name in ("TS_AUTHKEY", "DEEPSEEK_API_KEY", "TUTOR_GOOGLE_CLIENT_SECRET", "TUTOR_AI_TOKEN"):
        assert f"${{{name}" in text, name
    assert "${TUTOR_AI_TOKEN:?" in text, "sem o segredo entre o site e a IA, o compose nem sobe"
    example = (DEPLOY / ".env.example").read_text(encoding="utf-8")
    for linha in example.splitlines():
        if "=" in linha and not linha.lstrip().startswith("#"):
            chave, valor = linha.split("=", 1)
            assert valor in ("", "publico", "admin@tutor.local", "0", "30"), f"{chave} tem valor no exemplo"
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "deploy/.env" in gi


def _ignored(rules: list[str], path: str) -> bool:
    """Interpreta um .dockerignore (a última regra que casa vence; "!" reinclui)."""
    ignored = False
    for rule in rules:
        neg = rule.startswith("!")
        pat = rule[1:] if neg else rule
        hit = fnmatch.fnmatch(path, pat) or any(fnmatch.fnmatch(path, pat + "/*" * i) for i in range(1, 4)) \
            or fnmatch.fnmatch(path, "*/" + pat) or (not any(ch in pat for ch in "*?[") and path.startswith(pat.rstrip("/") + "/"))
        if hit:
            ignored = not neg
    return ignored


def test_site_image_never_carries_the_database_or_credentials():
    rules = [r.strip() for r in (DEPLOY / "site.Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines() if r.strip() and not r.startswith("#")]
    for must_go in ("site/app/config.local.php", "site/app/ia-token.local", "site/database/tutor.sqlite", "site/database/teste-publico.sqlite",
                    "site/database/tutor.sqlite-journal", "site/database/tutor.sqlite.bak-conteudo", "site/database/outbox/x.eml", "deploy/.env", "data/db/tutor.db"):
        assert _ignored(rules, must_go), f"{must_go} iria para a imagem"
    for must_stay in ("site/app/ia.php", "site/public/aula.php", "site/database/esquema.sqlite.sql", "site/database/esquema.mysql.sql",
                      "site/database/instalar.php", "site/database/semente.json", "site/roteador.php", "deploy/entrypoint-site.sh"):
        assert not _ignored(rules, must_stay), f"{must_stay} precisa estar na imagem"


def test_ia_image_has_code_and_content_but_no_data_or_secrets():
    rules = [r.strip() for r in (DEPLOY / "ia.Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines() if r.strip() and not r.startswith("#")]
    for must_go in ("data/db/tutor.db", "data/ai/matematica.db", "site/app/config.local.php", "tests/test_ai.py", "deploy/.env"):
        assert _ignored(rules, must_go), must_go
    for must_stay in ("src/tutor/ai/orchestrator.py", "config/ai.yaml", "config/site_conteudo.yaml", "config/site_textos/matematica/probabilidade.md",
                      "scripts/serve_ai.py", "requirements-web.lock"):
        assert not _ignored(rules, must_stay), must_stay


def test_tailscale_serve_configs_proxy_to_the_site_and_differ_only_in_funnel():
    pub = json.loads((DEPLOY / "tailscale" / "serve-publico.json").read_text(encoding="utf-8"))
    priv = json.loads((DEPLOY / "tailscale" / "serve-privado.json").read_text(encoding="utf-8"))
    for cfg in (pub, priv):
        assert cfg["TCP"]["443"]["HTTPS"] is True
        assert cfg["Web"]["${TS_CERT_DOMAIN}:443"]["Handlers"]["/"]["Proxy"] == "http://site:8080"
    assert pub["AllowFunnel"] == {"${TS_CERT_DOMAIN}:443": True} and priv["AllowFunnel"] == {"${TS_CERT_DOMAIN}:443": False}
    assert {**pub, "AllowFunnel": None} == {**priv, "AllowFunnel": None}


def test_publico_ia_profile_only_adds_the_ai_path_and_nothing_else():
    """Perfil para a hospedagem compartilhada falar com a IA: o site continua em "/", e só /ai/ vai para o serviço de IA."""
    pub = json.loads((DEPLOY / "tailscale" / "serve-publico.json").read_text(encoding="utf-8"))
    ia = json.loads((DEPLOY / "tailscale" / "serve-publico-ia.json").read_text(encoding="utf-8"))
    chave = "${TS_CERT_DOMAIN}:443"
    handlers = ia["Web"][chave]["Handlers"]
    assert set(handlers) == {"/", "/ai/"} and handlers["/"] == pub["Web"][chave]["Handlers"]["/"]
    assert handlers["/ai/"]["Proxy"].startswith("http://ia:8788/ai") and ia["AllowFunnel"] == pub["AllowFunnel"] and ia["TCP"] == pub["TCP"]


def test_entrypoint_is_a_unix_script_that_installs_migrates_and_updates():
    raw = (DEPLOY / "entrypoint-site.sh").read_bytes()
    assert b"\r" not in raw, "fim de linha do Windows quebra o script no Linux"
    text = raw.decode("utf-8")
    assert text.startswith("#!/bin/sh") and "set -eu" in text
    for etapa in ("database/instalar.php", "database/migrar.php", "database/atualizar-conteudo.php"):
        assert etapa in text
    assert text.index("instalar.php") < text.index("migrar.php") < text.index("atualizar-conteudo.php") < text.index("exec php -S")
    attrs = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "deploy/*.sh text eol=lf" in attrs


def test_dockerfiles_run_unprivileged_and_do_not_use_latest_or_copy_everything():
    for name in ("site.Dockerfile", "ia.Dockerfile"):
        text = (DEPLOY / name).read_text(encoding="utf-8")
        assert re.search(r"^USER (www-data|tutor)$", text, re.M), name
        assert "COPY . " not in text and "ADD " not in text, name
        assert "HEALTHCHECK" in text, name
    assert "0.0.0.0" in (DEPLOY / "ia.Dockerfile").read_text(encoding="utf-8")          # só dentro da rede do compose; a porta não é publicada
