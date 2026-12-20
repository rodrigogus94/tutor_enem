"""Escopo por EVIDÊNCIA (D44b): decide se a dúvida é de estudo, separado de "há trecho que a fundamente".

Antes, a mesma conta de palavras da busca decidia as duas coisas, e a pergunta do aluno ("como sei se a parábola abre pra cima?")
caía em "sem base" ou "fora do escopo" mesmo sendo do assunto. Agora o escopo tem camadas, das mais baratas para as mais caras:
  1. desvio explícito (lista de `config/ai_glossario.yaml`, tarefa fora do escopo): a PARTE desviada é descartada antes de tudo;
  2. glossário do assunto (como o aluno fala) e sinais matemáticos (x², =, 4x, f(x)) em assunto de Matemática;
  3. trechos que cobrem a pergunta (a regra antiga) e, se houver modelo local, embeddings;
  4. último recurso, só na dúvida e só com o consentimento: uma chamada curta que responde DENTRO ou FORA (feita no orquestrador).
Sem nenhuma evidência, a pergunta é "fora do escopo" e NUNCA chega ao modelo. Estas camadas só ACRESCENTAM entendimento do que é estudo:
os guardrails e as regras de `ai_regras.yaml` continuam valendo antes de tudo.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from tutor.ai.glossary import Glossary
from tutor.ai.scope import Scope
from tutor.ai.textutil import content_words

# Onde um pedido "quebra" em partes: pontuação e conectores que costumam introduzir o desvio ("... usando um anime", "e depois me conta...").
_SPLIT = re.compile(
    r"(?<=[?!.;:])\s+|\s*[;,]\s*|\s+(?:e\s+depois|e\s+tamb[eé]m|e\s+aproveita|aproveita(?:\s+e)?|e\s+j[aá]\s+que|j[aá]\s+que|usando|utilizando|"
    r"com\s+personagens|com\s+exemplos?\s+de|no\s+estilo|como\s+se\s+fosse|mas|por[eé]m|depois|e\s+me|e\s+o\s+que|e\s+quem|e\s+qual|e\s+quais|"
    r"pra\s+eu|para\s+eu)\s+", re.IGNORECASE)

_MATH_CHARS = re.compile(r"[²³√∛π∆Δ≤≥≠±×÷]")
_MATH_PATTERNS = (
    re.compile(r"\b[a-z]\s*\(\s*[a-z0-9]\s*\)\s*="),            # f(x) =
    re.compile(r"[a-z0-9)\]]\s*=\s*[-+(]?\s*[a-z0-9(]"),          # y = x - 3, x2 - 5x + 6 = 0
    re.compile(r"(?<![a-z0-9])\d+\s*[a-z](?![a-z])"),             # 4x, 2a (coeficiente)
    re.compile(r"\d\s*[-+*/^]\s*\d"),                              # 3 + 4, 2^5
    re.compile(r"\b[a-z]\s*\^\s*\d"),                              # x^2
    re.compile(r"\d\s*:\s*\d"),                                    # escala 1:50.000, razão 3:2
    re.compile(r"\d+\s*%"),                                       # 15%
    re.compile(r"\b\d+\s*/\s*\d+\b"),                             # 1/2, 1/50.000
)


@dataclass(frozen=True)
class Split:
    study: str              # o que sobra do pedido depois de tirar o desvio
    dropped: int            # quantas partes foram tiradas
    category: str | None    # categoria da primeira parte tirada (só para o contador de segurança; nunca o texto)


class Scoping:
    def __init__(self, glossary: Glossary, scope: Scope) -> None:
        self.glossary, self.scope = glossary, scope

    def off_clause(self, clause: str) -> str | None:
        cat = self.glossary.off_topic(clause)
        if cat:
            return cat
        if self.scope.task(clause):
            return "tarefa"
        return None

    def split(self, question: str) -> Split:
        """Separa o estudo do desvio: tira as partes que citam algo fora do estudo e devolve só o resto. Se nada foi desviado, a pergunta
        volta intacta. Na dúvida entre estudo e desvio de uma mesma parte, a parte sai (prefere-se recusar com sugestão)."""
        parts = [p for p in _SPLIT.split(question) if p and p.strip()]
        if len(parts) <= 1:
            cat = self.off_clause(question)
            return Split("" if cat else question, 1 if cat else 0, cat)
        kept, dropped, first = [], 0, None
        for p in parts:
            cat = self.off_clause(p)
            if cat:
                dropped += 1
                first = first or cat
            elif Scoping.has_content(p):                                  # sobra de conector ("e", "depois") não é parte do estudo
                kept.append(p.strip(" .,;:!?"))
        if not dropped:
            return Split(question, 0, None)
        return Split(". ".join(k for k in kept if k), dropped, first)

    @staticmethod
    def math_signal(text: str) -> bool:
        """A pergunta tem cara de conta ou de fórmula (x², =, 4x, f(x), %, 1/2)?"""
        t = text.lower()
        return bool(_MATH_CHARS.search(t)) or any(p.search(t) for p in _MATH_PATTERNS)

    @staticmethod
    def has_content(text: str) -> bool:
        return bool(content_words(text)) or Scoping.math_signal(text)


def load_suggestions(root: Path) -> dict[str, list[str]]:
    """Perguntas de exemplo por assunto ("área/assunto"), para a recusa ajudar: as dos testes de escopo e as de aluno."""
    out: dict[str, list[str]] = {}
    for name, key in (("ai_perguntas_naturais.yaml", "naturais"), ("ai_perguntas_teste.yaml", "dentro_do_assunto")):
        path = Path(root) / "config" / name
        if path.is_file():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for topic, qs in (data.get(key) or {}).items():
                for q in qs:
                    if q not in out.setdefault(topic, []):
                        out[topic].append(q)
    return out
