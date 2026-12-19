"""Interface de provedores: formatos, chaves, consentimento e flag."""
from pathlib import Path

import pytest

from tutor import db
from tutor.providers import (ConsentRequired, ProviderConfig, ProviderError, build_provider,
                             load_provider_configs, sync_providers)

CONFIGS = Path(__file__).resolve().parent.parent / "config" / "provedores.yaml"


class Recorder:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def __call__(self, url, headers, body, timeout):
        self.calls.append((url, headers, body))
        return self.reply


def make(formato, reply, tipo="api", modelo="modelo-teste", **extra):
    cfg = ProviderConfig("p", tipo, formato, "https://exemplo.test/v1", modelo, "P_KEY", extra)
    t = Recorder(reply)
    return build_provider(cfg, env={"P_KEY": "segredo-123"}, transport=t, enabled=True), t


def test_openai_format_request_and_response():
    prov, t = make("openai", {"choices": [{"message": {"content": "olá"}}]})
    assert prov.generate("oi", system="seja breve", max_tokens=50) == "olá"
    url, headers, body = t.calls[0]
    assert headers["Authorization"] == "Bearer segredo-123"
    assert body["model"] == "modelo-teste" and body["stream"] is False
    assert body["messages"] == [{"role": "system", "content": "seja breve"}, {"role": "user", "content": "oi"}]


def test_anthropic_format_request_and_response():
    prov, t = make("anthropic", {"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]})
    assert prov.generate("oi", system="curto") == "ab"
    _, headers, body = t.calls[0]
    assert headers["x-api-key"] == "segredo-123" and headers["anthropic-version"] == "2023-06-01"
    assert body["max_tokens"] == 1024 and body["system"] == "curto"
    assert body["messages"] == [{"role": "user", "content": "oi"}]


def test_ollama_format_needs_no_key_and_is_local():
    cfg = ProviderConfig("o", "local", "ollama", "http://localhost:11434/api/chat", "m", None)
    t = Recorder({"message": {"content": "ok"}})
    prov = build_provider(cfg, env={}, transport=t, enabled=True)
    assert prov.generate("oi", student_text=True) == "ok"          # local: sem consentimento de API
    _, headers, body = t.calls[0]
    assert headers == {} and body["stream"] is False and body["model"] == "m"


@pytest.mark.parametrize("fmt", ["openai", "anthropic", "ollama"])
def test_unexpected_response_is_an_error_not_a_guess(fmt):
    prov, _ = make(fmt, {"inesperado": 1})
    with pytest.raises(ProviderError, match="formato esperado"):
        prov.generate("oi")


def test_student_text_to_an_api_requires_explicit_consent():
    prov, t = make("openai", {"choices": [{"message": {"content": "x"}}]})
    with pytest.raises(ConsentRequired):
        prov.generate("texto da redação", student_text=True)
    assert t.calls == []                                          # nada foi enviado
    assert prov.generate("texto da redação", student_text=True, consent=True) == "x"


def test_providers_are_off_unless_enabled_and_need_model_and_key():
    cfg = ProviderConfig("p", "api", "openai", "https://x.test", "m", "P_KEY")
    with pytest.raises(ProviderError, match="desligados"):
        build_provider(cfg, env={"P_KEY": "k"})
    assert build_provider(cfg, env={"P_KEY": "k", "TUTOR_ENABLE_PROVIDERS": "1"})
    with pytest.raises(ProviderError, match="P_KEY"):
        build_provider(cfg, env={}, enabled=True)
    with pytest.raises(ProviderError, match="modelo"):
        build_provider(ProviderConfig("p", "api", "openai", "https://x.test", "", "P_KEY"),
                       env={"P_KEY": "k"}, enabled=True)


def test_key_never_appears_in_repr_or_errors():
    prov, _ = make("openai", {"choices": [{"message": {"content": "x"}}]})
    assert "segredo-123" not in repr(prov) and "segredo-123" not in str(vars(prov.cfg))


def test_repo_config_has_no_keys_only_the_chosen_models_and_loads():
    cfgs = load_provider_configs(CONFIGS)
    assert set(cfgs) == {"deepseek", "openai", "anthropic", "ollama", "openrouter"}
    chosen = {n: c.modelo for n, c in cfgs.items() if c.modelo}
    assert chosen == {"deepseek": "deepseek-flash", "anthropic": "claude-haiku-5-5"}     # decisão D37; os outros seguem vazios
    text = CONFIGS.read_text(encoding="utf-8").lower()
    assert "sk-" not in text and "api_key:" not in text


def test_config_with_a_key_inside_is_refused(tmp_path):
    bad = tmp_path / "p.yaml"
    bad.write_text("provedores:\n  x:\n    tipo: api\n    formato: openai\n    url: https://x.test\n    chave: abc\n", encoding="utf-8")
    with pytest.raises(ProviderError, match="chave_env"):
        load_provider_configs(bad)


def test_sync_writes_no_key_columns():
    conn = db.connect(":memory:"); db.init_db(conn)
    sync_providers(conn, load_provider_configs(CONFIGS), active="ollama")
    rows = conn.execute("SELECT * FROM providers").fetchall()
    assert len(rows) == 5 and [r["nome"] for r in rows if r["ativo"]] == ["ollama"]
