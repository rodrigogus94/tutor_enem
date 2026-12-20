"""Texto para recuperação e roteamento: normalização, radicais e TF-IDF esparso, sem dependências externas."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

from tutor.search import STOPWORDS

_WORD = re.compile(r"[a-z0-9]+")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def norm(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def stem(token: str) -> str:
    """Radical aproximado: prefixo de 6 letras nas palavras longas (mesma regra da busca, D20)."""
    return token[:6] if len(token) > 6 else token


# Palavras de cortesia e de pedido ("poderia me explicar...", "gostaria de saber..."): não dizem sobre o QUÊ é a dúvida e
# diluíam a pergunta ("poderia me explicar o que é Tema?" era recusada, "o que é Tema?" não). Saem só da PERGUNTA, nunca do conteúdo.
FILLER = frozenset("""poderia poderiam podia pode podem pude favor gostaria gostaríamos queria quero preciso precisava ajudar ajuda ajude
ajudam explicar explique explica explicam entender compreender saber dizer diga fala fale falar mostrar mostre oi ola boa dia tarde noite
obrigado obrigada pergunta duvida duvidas""".split())


def words(text: str) -> list[str]:
    return [t for t in _WORD.findall(norm(text)) if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


def query_words(text: str) -> list[str]:
    """Palavras úteis de uma PERGUNTA: sem as de cortesia e de pedido."""
    return [w for w in words(text) if w not in FILLER]


def content_words(text: str) -> list[str]:
    """Palavras de CONTEÚDO de uma pergunta: como `query_words`, sem números nem fórmulas ("4x", "3", "x2").
    Números e símbolos não aparecem nos textos de apoio do jeito que o aluno os escreve e diluíam a cobertura
    ("Como acho o vértice de y = x² - 4x + 3?" tinha cobertura 0,25). Eles continuam valendo no cache (`numbers`) e como sinal de escopo."""
    return [w for w in query_words(text) if not any(c.isdigit() for c in w)]


def features(text: str, bigrams: bool = True, query: bool = False) -> list[str]:
    """Radicais das palavras úteis, mais pares de radicais vizinhos (dão especificidade: "juros compostos").
    `query=True` descarta as palavras de cortesia e de pedido (só para perguntas)."""
    st = [stem(w) for w in (query_words(text) if query else words(text))]
    return st + ([f"{a}_{b}" for a, b in zip(st, st[1:])] if bigrams else [])


def numbers(text: str) -> tuple[str, ...]:
    """Números citados na pergunta, em ordem. Duas perguntas só são "a mesma" se citarem os mesmos números."""
    return tuple(n.replace(",", ".") for n in _NUMBER.findall(text))


def question_key(text: str) -> str:
    """Forma canônica da pergunta para o cache exato: sem acento, sem pontuação, radicais em ordem de aparição."""
    return " ".join(query_words(text))


class Idf:
    """Pesos IDF de um corpus pequeno. Serializável (o índice por área guarda isto)."""

    def __init__(self, idf: dict[str, float], default: float) -> None:
        self.idf, self.default = idf, default

    @classmethod
    def fit(cls, docs: list[list[str]]) -> "Idf":
        n = len(docs)
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))
        idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        return cls(idf, math.log(n + 1) + 1.0)

    def vector(self, feats: list[str]) -> dict[str, float]:
        tf = Counter(feats)
        vec = {t: (1 + math.log(c)) * self.idf.get(t, self.default) for t, c in tf.items()}
        norm_ = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm_ for t, v in vec.items()}

    def to_json(self) -> dict:
        return {"idf": self.idf, "default": self.default}

    @classmethod
    def from_json(cls, data: dict) -> "Idf":
        return cls(data["idf"], data["default"])


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(t, 0.0) for t, v in a.items())


def centroid(vectors: list[dict[str, float]]) -> dict[str, float]:
    acc: Counter[str] = Counter()
    for v in vectors:
        acc.update(v)
    norm_ = math.sqrt(sum(x * x for x in acc.values())) or 1.0
    return {t: x / norm_ for t, x in acc.items()}
