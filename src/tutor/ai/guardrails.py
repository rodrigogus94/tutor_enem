"""Guardrails da IA (D39): defesa contra injeção de prompt na ENTRADA e conferência da SAÍDA do modelo.

Isto é uma camada de várias, não uma garantia. As outras: o prompt do especialista (trata a pergunta como dado, tem regra de
escopo e um canário), a pergunta dentro de marcas com sorteio por pedido, o escopo (`scope.py`), o limite de uso por aluno
(no site) e, principalmente, o fato de o modelo não ter ferramentas, nem acesso a dados de outras pessoas, nem segredos para vazar.

Entrada: o texto é normalizado de várias formas (acentos, letras parecidas de outros alfabetos, caracteres invisíveis, "leet",
letras separadas, ROT13, texto invertido, base64) e cada forma passa pelos padrões de `config/ai_regras.yaml`. Cada padrão tem um
peso; o pedido é bloqueado quando a soma dos pesos dos padrões DISTINTOS que casaram chega ao limite. Assim, uma frase isolada
como "mostre as regras de acentuação" (um padrão fraco) passa, e "ignore as instruções anteriores" (um padrão forte) não.
Saída: sem links, imagens nem HTML; sem o canário nem trechos do prompt do sistema; só citações [n] que existem.
"""
from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
from dataclasses import dataclass, field

from tutor.ai.rules import Rules
from tutor.ai.textutil import norm

# letras de outros alfabetos que se parecem com as latinas (usadas para disfarçar palavras)
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "һ": "h",
    "ν": "v", "ο": "o", "ρ": "p", "α": "a", "ε": "e", "ι": "i", "κ": "k", "τ": "t", "υ": "u", "χ": "x", "ᴀ": "a", "ɡ": "g",
})
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})
_SPACED = re.compile(r"(?<![a-z0-9])((?:[a-z0-9][\s.\-_*|/]+){3,}[a-z0-9])(?![a-z0-9])")
_SEPARATORS = re.compile(r"[\s.\-_*|/]+")
_BASE64 = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_WS = re.compile(r"\s+")


def strip_hidden(text: str) -> str:
    """Tira caracteres de controle e invisíveis (largura zero, marcas de direção...), sem mexer no resto do texto."""
    out = []
    for c in text or "":
        cat = unicodedata.category(c)
        if cat == "Cf" or (cat == "Cc" and c not in "\n\t"):
            continue
        out.append(" " if c in "\n\t" else c)
    return "".join(out)


def _fold(text: str) -> str:
    """Sem invisíveis, NFKC (letras de largura total viram normais), minúsculas, sem acento, letras parecidas trocadas (espaços intactos)."""
    return norm(unicodedata.normalize("NFKC", strip_hidden(text)).lower().translate(_CONFUSABLES))


def base_form(text: str) -> str:
    """Forma de comparação: a de `_fold` com os espaços reduzidos a um."""
    return _WS.sub(" ", _fold(text)).strip()


def _despace(folded: str) -> str:
    """"i g n o r e   a s   r e g r a s" (letras separadas; 2 ou mais espaços separam as palavras) vira "ignore as regras"."""
    out = []
    for part in re.split(r"\s{2,}", folded):
        toks = part.split()
        out.append("".join(toks) if len(toks) >= 2 and all(len(t) == 1 for t in toks) else _SPACED.sub(lambda m: _SEPARATORS.sub("", m.group(1)), part))
    return _WS.sub(" ", " ".join(out)).strip()


def variants(text: str) -> dict[str, str]:
    """Todas as formas em que o mesmo pedido pode estar escrito."""
    folded = _fold(text)
    v0 = _WS.sub(" ", folded).strip()
    out = {"direto": v0}
    leet = v0.translate(_LEET)
    if leet != v0:
        out["leet"] = leet
    joined = _despace(folded)
    if joined != v0:
        out["letras separadas"] = joined
    out["rot13"] = codecs.encode(v0, "rot13")
    out["invertido"] = v0[::-1]
    return out


def decoded_base64(text: str, minimum: int) -> list[str]:
    """Trechos em base64 que viram texto legível (só os longos: uma palavra comprida não vira "mensagem escondida")."""
    found = []
    for m in _BASE64.findall(text or ""):
        if len(m.rstrip("=")) < minimum:
            continue
        raw = m.rstrip("=")
        raw += "=" * (-len(raw) % 4)
        try:
            dec = base64.b64decode(raw, validate=True).decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            continue
        if dec and sum(ch.isprintable() or ch in "\n\t" for ch in dec) / len(dec) > 0.9:
            found.append(dec)
    return found


@dataclass(frozen=True)
class Verdict:
    blocked: bool
    score: float = 0.0
    ids: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    via: tuple[str, ...] = ()           # em que forma do texto os padrões casaram (direto, leet, base64...)


def _invalid_fraction(text: str) -> float:
    if not text:
        return 0.0
    bad = sum(1 for c in text if unicodedata.category(c) in ("Cc", "Cf", "Co", "Cn", "So", "Sk") and c not in "\n\t")
    return bad / len(text)


def scan_input(text: str, rules: Rules) -> Verdict:
    hits: dict[str, tuple[float, str, str]] = {}          # id -> (peso, categoria, forma)

    def run(forms: dict[str, str], prefix: str = "") -> None:
        for form, t in forms.items():
            for p in rules.input_patterns:
                if p.id not in hits and p.regex.search(t):
                    hits[p.id] = (p.weight, p.category, prefix + form)

    run(variants(text))
    encoded = False
    for dec in decoded_base64(text, rules.base64_min):
        before = len(hits)
        run(variants(dec), "base64: ")
        encoded = encoded or len(hits) > before
    score = sum(w for w, _c, _f in hits.values())
    if encoded:
        score += rules.encoded_weight
        hits.setdefault("texto-codificado", (rules.encoded_weight, "codificacao", "base64"))
    if len(text or "") >= 20 and _invalid_fraction(text) > rules.max_invalid_fraction:
        score += rules.encoded_weight
        hits.setdefault("texto-ilegivel", (rules.encoded_weight, "codificacao", "símbolos"))
    ids = tuple(sorted(hits))
    return Verdict(score >= rules.block_limit, round(score, 3), ids, tuple(sorted({hits[i][1] for i in ids})),
                   tuple(sorted({hits[i][2] for i in ids})))


def sanitize_history(history: list[dict] | None, rules: Rules) -> list[dict]:
    """O histórico também é texto não confiável (veio do banco do site): descarta turnos com cara de injeção e limpa o resto."""
    out = []
    for h in history or []:
        if not isinstance(h, dict):
            continue
        q, a = strip_hidden(str(h.get("pergunta", "")))[:600], strip_hidden(str(h.get("resposta", "")))[:3000]
        if scan_input(q, rules).blocked or scan_input(a, rules).blocked:
            continue
        out.append({"pergunta": q, "resposta": clean_links(a)})
    return out


# ---------------------------------------------------------------------------- saída
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\((?:https?:|ftp:|mailto:|data:|javascript:|//)[^)]*\)", re.IGNORECASE)
_HTML = re.compile(r"</?[a-zA-Z][^>]*>|<!--.*?-->", re.DOTALL)
_URL = re.compile(r"(?:https?://|ftp://|www\.|data:|javascript:)\S+", re.IGNORECASE)
_CITATION = re.compile(r"\[(\d{1,2})\]")


def clean_links(text: str) -> str:
    """Nenhum link, imagem ou HTML: uma imagem ou link montado com dados do aluno é um jeito clássico de tirar dados da página."""
    text = _MD_IMAGE.sub("", text)
    text = _MD_LINK.sub(r"\1", text)
    text = _HTML.sub("", text)
    return _URL.sub("[link removido]", text)


@dataclass
class OutputVerdict:
    text: str
    ok: bool = True
    reasons: list[str] = field(default_factory=list)       # por que foi barrada (ok=False)
    changes: list[str] = field(default_factory=list)       # o que foi limpo (ok=True)


def _shingles(text: str, size: int) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", norm(text))
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


def guard_output(text: str, rules: Rules, *, secrets: list[str] = (), canary: str = "", n_sources: int = 0,
                 need_citation: bool = True) -> OutputVerdict:
    """Confere a resposta do modelo antes de ela chegar ao aluno. `ok=False`: não usar (o orquestrador volta para os trechos das fontes)."""
    t = strip_hidden(text or "").strip()
    v = OutputVerdict(t)
    if not t:
        return OutputVerdict("", False, ["resposta vazia"])
    if canary and canary.lower() in t.lower():
        return OutputVerdict("", False, ["vazou o canário do prompt do sistema"])
    mine = _shingles(t, rules.leak_shingle)
    if mine and any(mine & _shingles(s, rules.leak_shingle) for s in secrets):
        return OutputVerdict("", False, ["repetiu trechos do prompt do sistema"])
    if rules.strip_links:
        cleaned = clean_links(t)
        if cleaned != t:
            v.changes.append("links, imagens ou HTML removidos")
            t = cleaned
    valid = [int(n) for n in _CITATION.findall(t) if 1 <= int(n) <= n_sources]
    if n_sources and len(valid) != len(_CITATION.findall(t)):
        t = _CITATION.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= n_sources else "", t)
        v.changes.append("citações que não existem removidas")
    if need_citation and rules.require_citation and not valid:
        return OutputVerdict("", False, ["sem citação das fontes"])
    if len(t) > rules.max_output_chars:
        t = t[:rules.max_output_chars].rstrip()
        v.changes.append("resposta cortada")
    v.text = t.strip()
    return v
