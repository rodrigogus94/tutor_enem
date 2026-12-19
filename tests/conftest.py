"""Configuração comum dos testes."""
import os

import pytest

# Os servidores PHP dos testes não podem ler o site/app/config.local.php de quem desenvolve (traz credenciais reais do Google).
os.environ["TUTOR_SEM_CONFIG_LOCAL"] = "1"


@pytest.fixture(autouse=True)
def _hosts_do_cliente_de_teste(monkeypatch):
    """O TestClient usa o host "testserver"; a API local só aceita a própria máquina por padrão."""
    monkeypatch.setenv("TUTOR_ALLOWED_HOSTS", "testserver")
