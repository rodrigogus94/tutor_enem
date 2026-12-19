"""Interface única de provedores de geração (API ou modelo local).

Regras do projeto (prompt, seção 2, item 7):
- nomes e versões de modelo ficam em `config/provedores.yaml`, nunca no código;
- a chave vem de variável de ambiente e nunca é gravada (nem no banco, nem em log, nem em repr);
- provedores ficam desligados por padrão (flag), porque o produto é offline;
- texto do aluno só vai a uma API com consentimento explícito.

Formatos conferidos na documentação oficial em 17/12/2026 (ver FONTES.md): Anthropic
Messages, OpenAI Chat Completions, DeepSeek (mesmo formato do OpenAI) e Ollama /api/chat.
Não se presume compatibilidade entre eles: cada formato tem a sua classe.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Protocol

import yaml

ENABLE_ENV = "TUTOR_ENABLE_PROVIDERS"
USER_AGENT = "tutor-enem/0.1 (projeto educacional)"


class ProviderError(RuntimeError):
    pass


class ConsentRequired(ProviderError):
    pass


# transporte: (url, headers, corpo) -> JSON da resposta. Trocável nos testes.
Transport = Callable[[str, dict, dict, float], dict]


def http_transport(url: str, headers: dict, body: dict, timeout: float = 120.0) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:           # não repete o corpo: pode ecoar dados
        raise ProviderError(f"o provedor respondeu HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise ProviderError(f"falha de rede ao chamar o provedor: {e}") from None


@dataclass(frozen=True)
class ProviderConfig:
    nome: str
    tipo: str            # 'api' | 'local'
    formato: str         # 'openai' | 'anthropic' | 'ollama'
    url: str
    modelo: str
    chave_env: str | None = None
    extras: Mapping = field(default_factory=dict)


@dataclass(frozen=True)
class Generation:
    """Texto gerado e o consumo informado pelo provedor (0 quando ele não informa)."""
    text: str
    tokens_in: int = 0
    tokens_out: int = 0


def _int(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


class Provider(Protocol):
    nome: str
    modelo: str
    tipo: str

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 student_text: bool = False, consent: bool = False) -> str: ...

    def generate_with_usage(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                            student_text: bool = False, consent: bool = False) -> Generation: ...


class _Base:
    def __init__(self, cfg: ProviderConfig, key: str | None, transport: Transport) -> None:
        self.cfg, self._key, self._transport = cfg, key, transport
        self.nome, self.modelo, self.tipo = cfg.nome, cfg.modelo, cfg.tipo

    def __repr__(self) -> str:                  # nunca mostra a chave
        return f"<{type(self).__name__} {self.nome} modelo={self.modelo}>"

    def _guard(self, student_text: bool, consent: bool) -> None:
        if student_text and self.tipo == "api" and not consent:
            raise ConsentRequired("enviar texto do aluno a uma API exige consentimento explícito")

    def _post(self, headers: dict, body: dict) -> dict:
        return self._transport(self.cfg.url, headers, body, 120.0)

    def generate(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False) -> str:
        return self.generate_with_usage(prompt, system=system, max_tokens=max_tokens,
                                        student_text=student_text, consent=consent).text


class OpenAICompatible(_Base):
    """OpenAI Chat Completions e DeepSeek (documentado como compatível com o formato da OpenAI)."""

    def generate_with_usage(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False):
        self._guard(student_text, consent)
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}]
        data = self._post({"Authorization": f"Bearer {self._key}"},
                          {"model": self.modelo, "messages": messages, "stream": False,
                           "max_tokens": max_tokens})
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("resposta fora do formato esperado (choices[0].message.content)") from None
        usage = data.get("usage") if isinstance(data, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        return Generation(text, _int(usage.get("prompt_tokens")), _int(usage.get("completion_tokens")))


class AnthropicMessages(_Base):
    def generate_with_usage(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False):
        self._guard(student_text, consent)
        body = {"model": self.modelo, "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
        data = self._post({"x-api-key": self._key or "",
                           "anthropic-version": str(self.cfg.extras.get("anthropic_version", "2023-06-01"))},
                          body)
        try:
            blocks = [b["text"] for b in data["content"] if b.get("type") == "text"]
            if not blocks:
                raise KeyError
            text = "".join(blocks)
        except (KeyError, TypeError):
            raise ProviderError("resposta fora do formato esperado (content[].text)") from None
        usage = data.get("usage") if isinstance(data, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        return Generation(text, _int(usage.get("input_tokens")), _int(usage.get("output_tokens")))


class OllamaChat(_Base):
    def generate_with_usage(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False):
        self._guard(student_text, consent)
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}]
        data = self._post({}, {"model": self.modelo, "messages": messages, "stream": False,
                               "options": {"num_predict": max_tokens}})
        try:
            text = data["message"]["content"]
        except (KeyError, TypeError):
            raise ProviderError("resposta fora do formato esperado (message.content)") from None
        return Generation(text, _int(data.get("prompt_eval_count")), _int(data.get("eval_count")))


FORMATS = {"openai": OpenAICompatible, "anthropic": AnthropicMessages, "ollama": OllamaChat}


def load_provider_configs(path: str | Path) -> dict[str, ProviderConfig]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = {}
    for nome, raw in (data.get("provedores") or {}).items():
        if raw.get("formato") not in FORMATS:
            raise ProviderError(f"{nome}: formato desconhecido {raw.get('formato')!r}")
        if raw.get("tipo") not in ("api", "local"):
            raise ProviderError(f"{nome}: tipo deve ser 'api' ou 'local'")
        if "chave" in raw or "key" in raw:
            raise ProviderError(f"{nome}: chaves não ficam no arquivo; use chave_env")
        extras = {k: v for k, v in raw.items() if k not in ("tipo", "formato", "url", "modelo", "chave_env")}
        out[nome] = ProviderConfig(nome, raw["tipo"], raw["formato"], raw["url"],
                                   str(raw.get("modelo") or ""), raw.get("chave_env"), extras)
    return out


def build_provider(cfg: ProviderConfig, *, env: Mapping[str, str] | None = None,
                   transport: Transport = http_transport, enabled: bool | None = None) -> Provider:
    env = os.environ if env is None else env
    if enabled is None:
        enabled = env.get(ENABLE_ENV, "") in ("1", "true", "sim")
    if not enabled:
        raise ProviderError(f"provedores desligados (o app é offline por padrão); ligue com {ENABLE_ENV}=1")
    if not cfg.modelo.strip():
        raise ProviderError(f"{cfg.nome}: informe o modelo em config/provedores.yaml")
    key = None
    if cfg.tipo == "api":
        key = env.get(cfg.chave_env or "")
        if not key:
            raise ProviderError(f"{cfg.nome}: defina a variável de ambiente {cfg.chave_env} com a sua chave")
    return FORMATS[cfg.formato](cfg, key, transport)


def sync_providers(conn, configs: Mapping[str, ProviderConfig], active: str | None = None) -> None:
    """Espelha a configuração (sem chave) na tabela `providers`."""
    for cfg in configs.values():
        conn.execute(
            "INSERT INTO providers (nome, tipo, modelo, ativo) VALUES (?,?,?,?)"
            " ON CONFLICT(nome) DO UPDATE SET tipo=excluded.tipo, modelo=excluded.modelo, ativo=excluded.ativo",
            (cfg.nome, cfg.tipo, cfg.modelo, int(cfg.nome == active)))
    conn.commit()
