"""Glossário por assunto (D44b): como o aluno FALA, ligado ao assunto em que a dúvida cabe.

Duas decisões diferentes dependiam da mesma conta de palavras da busca: (a) a pergunta é do assunto? e (b) há trecho que a fundamente?
Palavras do aluno ("acho", "pra", "abre pra cima", "delta") não aparecem no texto de apoio e derrubavam as duas. Aqui a (a) passa a
ter evidência própria: cada assunto tem grupos de termos, sinônimos e jeitos de falar (`config/ai_glossario.yaml`). Se a pergunta
cita qualquer termo de um grupo, ela é do assunto; e os termos do grupo entram na busca dos trechos (expansão da consulta).

Também guarda a lista do que NÃO é estudo (animes, jogos, esportes, celebridades, opinião política, receitas...). Ela só
ACRESCENTA recusas; não mexe nas regras de segurança de `ai_regras.yaml`.

Sintaxe dos termos: palavra ou expressão ("abre pra cima"); `a & b` = as duas partes em qualquer ordem; símbolos ("Δ", "b²") valem como texto.
Um termo com "~" na frente ("~probabilidade") é FRACO: existe também fora do estudo e, sozinho, só vale como sinal fraco.
Comparação sem acento e sem maiúsculas, palavra inteira, com o radical de 6 letras ("parábolas" = "parábola").
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from tutor.ai.textutil import norm, stem

_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(norm(text))]


def _has_alnum(text: str) -> bool:
    return bool(_TOKEN.search(norm(text)))


class _Term:
    """Um termo do glossário já preparado para comparar."""

    def __init__(self, raw: str) -> None:
        raw = raw.strip()
        self.weak = raw.startswith("~")                   # "~termo": palavra que também existe fora do estudo ("probabilidade", "média")
        self.raw = raw[1:].strip() if self.weak else raw
        self.parts = [p.strip() for p in self.raw.split("&") if p.strip()]
        self.compiled = [(_tokens(p), norm(p)) if _has_alnum(p) else ([], norm(p)) for p in self.parts]

    def matches(self, toks: list[str], flat: str) -> bool:
        for ptoks, pflat in self.compiled:
            if ptoks:
                n = len(ptoks)
                if not any(toks[i:i + n] == ptoks for i in range(len(toks) - n + 1)):
                    return False
            elif pflat not in flat:                       # símbolo (Δ, ², √): vale como texto
                return False
        return bool(self.compiled)


@dataclass(frozen=True)
class Match:
    key: str                  # "área/assunto"
    terms: tuple[str, ...]    # os termos do grupo que a pergunta citou
    group: tuple[str, ...]    # todos os termos do grupo (servem para ampliar a busca)
    strong: bool = True       # False se só termos "fracos" (~) foram citados: sozinhos não bastam para dizer que é estudo


class Glossary:
    def __init__(self, topics: dict[str, list[list[str]]], off: dict[str, list[str]]) -> None:
        self._topics = {k: [[_Term(t) for t in g] for g in groups] for k, groups in topics.items()}
        self._off = {cat: [_Term(t) for t in terms] for cat, terms in off.items()}

    @classmethod
    def load(cls, path: str | Path) -> "Glossary":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        def flat(items) -> list[str]:                       # a lista pode vir em vários grupos: junta tudo
            return [str(t) for x in items for t in (x if isinstance(x, list) else [x])]
        return cls({k: [[str(t) for t in g] for g in v] for k, v in (data.get("assuntos") or {}).items()},
                   {k: flat(v) for k, v in (data.get("fora_do_estudo") or {}).items()})

    @classmethod
    def empty(cls) -> "Glossary":
        return cls({}, {})

    @staticmethod
    def _prep(text: str) -> tuple[list[str], str]:
        return _tokens(text), norm(text)

    def keys(self) -> list[str]:
        return list(self._topics)

    def matches(self, text: str, key: str | None = None) -> list[Match]:
        toks, flat = self._prep(text)
        out = []
        for k, groups in self._topics.items():
            if key is not None and k != key:
                continue
            for g in groups:
                hit = [t for t in g if t.matches(toks, flat)]
                if hit:
                    out.append(Match(k, tuple(t.raw for t in hit), tuple(t.raw for t in g), any(not t.weak for t in hit)))
        return out

    def ranking(self, text: str, strong_only: bool = True) -> list[tuple[str, int]]:
        """Assuntos com evidência no texto, do que tem mais grupos citados para o que tem menos. Por padrão só conta evidência FORTE
        (termos sem "~"); com `strong_only=False` conta também os grupos que só citaram termos fracos."""
        score: dict[str, int] = {}
        for m in self.matches(text):
            if m.strong or not strong_only:
                score[m.key] = score.get(m.key, 0) + 1
        return sorted(score.items(), key=lambda kv: -kv[1])

    def expansion(self, text: str, key: str) -> str:
        """Termos de apoio para a busca: os dos grupos do assunto que a pergunta citou (sem símbolos)."""
        words: list[str] = []
        for m in self.matches(text, key):
            for term in m.group:
                if _has_alnum(term) and "&" not in term:
                    words.append(term)
        return " ".join(dict.fromkeys(words))

    def off_topic(self, text: str) -> str | None:
        """Categoria do que NÃO é estudo, se o texto cita algo dessa lista; senão None."""
        toks, flat = self._prep(text)
        for cat, terms in self._off.items():
            if any(t.matches(toks, flat) for t in terms):
                return cat
        return None
