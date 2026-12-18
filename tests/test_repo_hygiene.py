"""Garantias do repositório que o README promete: sem rede escondida, sem segredo, versões fixas.

São verificações estáticas: não provam que o código é seguro, só que as promessas simples
(offline por padrão, sem telemetria, sem chave, dependências fixas) não foram quebradas.
"""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "tutor"
SKIP_DIRS = {".venv", ".git", "data", "__pycache__", ".pytest_cache", "node_modules"}

# Só estes módulos podem falar com a rede: a montagem do banco (ZIP remoto do Inep) e a interface de provedores
NETWORK_ALLOWED = {SRC / "ingest" / "remote_zip.py", SRC / "providers" / "__init__.py"}
NETWORK_IMPORTS = re.compile(
    r"^\s*(?:import|from)\s+(urllib(?!\.parse)|http|socket|ssl|requests|httpx|aiohttp|smtplib|ftplib|websockets)\b", re.M)
TELEMETRY = re.compile(r"(?i)\b(sentry|telemetry|analytics|gtag|google-analytics|mixpanel|segment\.io)\b")
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                    r"|(?i:api[_-]?key)\s*[:=]\s*['\"][A-Za-z0-9_-]{16,}['\"]")


def tracked_text_files():
    for path in ROOT.rglob("*"):
        if not path.is_file() or SKIP_DIRS & set(path.relative_to(ROOT).parts):
            continue
        if path.suffix in {".py", ".md", ".yaml", ".yml", ".toml", ".html", ".txt", ".lock", ".json", ""} and path.stat().st_size < 2_000_000:
            yield path


def test_only_assembly_and_provider_modules_may_use_the_network():
    offenders = []
    for path in SRC.rglob("*.py"):
        if path not in NETWORK_ALLOWED and NETWORK_IMPORTS.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], f"módulos com acesso à rede fora da lista permitida: {offenders}"


def test_network_modules_are_not_imported_by_the_runtime_app():
    """A sessão, o provão, a agenda, a busca e a interface funcionam sem importar os módulos de rede."""
    runtime = ["session.py", "agenda.py", "exam.py", "search.py", "demo.py", "essay.py", "generation.py"]
    for name in runtime:
        text = (SRC / name).read_text(encoding="utf-8")
        assert "remote_zip" not in text, name
    app = (SRC / "web" / "app.py").read_text(encoding="utf-8")
    assert "remote_zip" not in app and "http_transport" not in app


def test_no_telemetry_and_no_third_party_resources_in_app_or_page():
    for path in list(SRC.rglob("*.py")) + list((SRC / "web" / "static").glob("*.html")):
        assert not TELEMETRY.search(path.read_text(encoding="utf-8")), path
    html = (SRC / "web" / "static" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"""(?:src|href)\s*=\s*["']https?://""", html)
    assert "@import" not in html and "fonts.googleapis" not in html


def test_no_secrets_anywhere_in_the_repository():
    hits = []
    for path in tracked_text_files():
        if path.name == "test_repo_hygiene.py":
            continue
        for m in SECRET.finditer(path.read_text(encoding="utf-8", errors="ignore")):
            hits.append(f"{path.relative_to(ROOT)}: {m.group(0)[:12]}…")
    assert hits == [], hits


def test_gitignore_keeps_data_and_keys_out_of_the_repository():
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for rule in ("data/raw/*", "data/db/*", "data/images/*", ".env", "*.key"):
        assert rule in text


def test_dependencies_are_pinned_everywhere():
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = list(cfg["project"]["dependencies"])
    for extra in cfg["project"]["optional-dependencies"].values():
        deps += extra
    assert deps and all("==" in d for d in deps), deps
    for lock in ("requirements-web.lock", "requirements.lock"):
        lines = [ln for ln in (ROOT / lock).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
        assert lines and all("==" in ln or ln.startswith("-e ") for ln in lines), lock


def test_install_runs_no_project_scripts_and_declares_no_entry_points():
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "scripts" not in cfg["project"] and "gui-scripts" not in cfg["project"]
    assert not (ROOT / "setup.py").exists()
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "pip install --no-cache-dir -r requirements-web.lock" in docker and "curl" not in docker and "wget" not in docker


def test_container_does_not_run_as_root_and_publishes_only_to_localhost():
    assert "USER tutor" in (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert '"127.0.0.1:8000:8000"' in (ROOT / "docker-compose.yml").read_text(encoding="utf-8")


def test_provider_config_in_the_repo_has_no_keys_or_models():
    text = (ROOT / "config" / "provedores.yaml").read_text(encoding="utf-8")
    assert re.findall(r"modelo:\s*(\S+)", text) == ['""'] * 4
    assert "chave:" not in text.replace("chave_env:", "")


def test_confidential_grader_manuals_are_not_used_by_the_product():
    """Os manuais das competências e o de situações de nota zero (FGV) trazem aviso de sigilo na p. 2
    ("não pode ser divulgado, distribuído, impresso ou utilizado" fora do curso de corretores). O produto
    só usa a Cartilha do Participante, que permite reprodução citando a fonte (D24)."""
    banned = re.compile(r"Competencia_[1-5]\.pdf|Situacoes_nota_zero|educacao_basica/enem/downloads/2020")
    hits = [str(p.relative_to(ROOT)) for p in list((ROOT / "src").rglob("*.py")) + list((ROOT / "scripts").glob("*.py"))
            + list((ROOT / "config").glob("*.yaml")) if banned.search(p.read_text(encoding="utf-8"))]
    assert hits == [], hits
    for name in ("redacao_criterios.yaml", "redacao_orientacoes.yaml"):
        text = (ROOT / "config" / name).read_text(encoding="utf-8")
        assert "cartilha_do_participante" in text and "citada a fonte" in text
