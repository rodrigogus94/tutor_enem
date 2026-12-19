"""Carrega as regras de segurança e de escopo da IA (`config/ai_regras.yaml`), separadas do código para qualquer pessoa auditar.

Duas partes independentes: `escopo` (sobre o QUE o especialista pode falar) e `guardrails` (COMO ele se protege).
Os padrões são expressões regulares aplicadas a texto sem acento e em minúsculas.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Pattern:
    id: str
    weight: float
    regex: "re.Pattern[str]"
    category: str = ""


def _compile(items: list[dict]) -> tuple[Pattern, ...]:
    return tuple(Pattern(str(i["id"]), float(i.get("peso", 1.0)), re.compile(str(i["regex"])), str(i.get("categoria", ""))) for i in items or [])


@dataclass(frozen=True)
class Rules:
    # escopo
    scope_token: str = "FORA_DO_ESCOPO"
    scope_messages: dict = field(default_factory=dict)
    greeting_words: frozenset = frozenset()
    greeting_max_words: int = 6
    off_tasks: tuple[Pattern, ...] = ()
    do_for_me: tuple[Pattern, ...] = ()
    # guardrails
    block_limit: float = 1.0
    guard_messages: dict = field(default_factory=dict)
    max_invalid_fraction: float = 0.35
    base64_min: int = 32
    encoded_weight: float = 0.6
    input_patterns: tuple[Pattern, ...] = ()
    require_citation: bool = True
    strip_links: bool = True
    leak_shingle: int = 7
    max_output_chars: int = 4000

    @classmethod
    def load(cls, path: str | Path) -> "Rules":
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        esc, gr = d.get("escopo", {}), d.get("guardrails", {})
        ent, sai = gr.get("entrada", {}), gr.get("saida", {})
        sau = esc.get("saudacoes", {})
        return cls(
            scope_token=str(esc.get("palavra_de_recusa_do_modelo", "FORA_DO_ESCOPO")),
            scope_messages={k: " ".join(str(v).split()) for k, v in (esc.get("mensagens") or {}).items()},
            greeting_words=frozenset(str(w) for w in sau.get("palavras", [])), greeting_max_words=int(sau.get("maximo_de_palavras", 6)),
            off_tasks=_compile(esc.get("tarefas_fora_do_escopo", [])), do_for_me=_compile(esc.get("fazer_o_trabalho_por_mim", [])),
            block_limit=float(gr.get("limite_bloqueio", 1.0)),
            guard_messages={k: " ".join(str(v).split()) for k, v in (gr.get("mensagens") or {}).items()},
            max_invalid_fraction=float(ent.get("maximo_de_caracteres_invalidos", 0.35)), base64_min=int(ent.get("base64_minimo", 32)),
            encoded_weight=float(ent.get("peso_texto_codificado", 0.6)), input_patterns=_compile(ent.get("padroes", [])),
            require_citation=bool(sai.get("exigir_citacao", True)), strip_links=bool(sai.get("remover_links", True)),
            leak_shingle=int(sai.get("tamanho_de_trecho_vazado", 7)), max_output_chars=int(sai.get("maximo_de_caracteres", 4000)))
