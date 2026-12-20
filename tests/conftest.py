"""Configuração comum dos testes."""
import os

import pytest

# Os servidores PHP dos testes não podem ler o site/app/config.local.php de quem desenvolve (traz credenciais reais do Google).
os.environ["TUTOR_SEM_CONFIG_LOCAL"] = "1"
# Nem carregam as questões reais do Inep que estejam em site/database/questoes.json (os testes usam as suas próprias, pequenas).
os.environ["TUTOR_SEM_QUESTOES"] = "1"


@pytest.fixture(autouse=True)
def _hosts_do_cliente_de_teste(monkeypatch):
    """O TestClient usa o host "testserver"; a API local só aceita a própria máquina por padrão."""
    monkeypatch.setenv("TUTOR_ALLOWED_HOSTS", "testserver")
