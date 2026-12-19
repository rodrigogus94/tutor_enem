"""Escopo da IA (D39): o especialista só trata de ESTUDO dos assuntos do site. Aqui ficam as regras sobre o QUE ele pode falar,
separadas dos guardrails (COMO ele se protege, em `guardrails.py`) e das regras do RAG (só responde com base nos trechos).

Três decisões do código, antes de qualquer chamada ao modelo:
  - cumprimento ou agradecimento ("oi", "obrigado"): resposta pronta;
  - tarefa que não é estudar ("escreva um poema", "traduza"), ou pedido para fazer o trabalho do aluno: recusa com explicação;
  - pergunta sem relação com nenhum assunto do site: o roteador vê que nenhum assunto se parece com ela (ver `Orchestrator.ask`).
O que sobra chega ao modelo, que tem a mesma regra no prompt (e responde só `FORA_DO_ESCOPO` quando a pergunta foge do assunto).
"""
from __future__ import annotations

import re

from tutor.ai.guardrails import base_form
from tutor.ai.rules import Rules

_HOW = re.compile(r"^(como|qual|quais|o que|oque|por que|porque|pq|onde|quando|posso|devo|pode|podem|preciso|quero entender|"
                  r"me explica|explique|explica)\b")
_WORD = re.compile(r"[a-z0-9]+")


class Scope:
    def __init__(self, rules: Rules) -> None:
        self.rules = rules

    def is_greeting(self, text: str) -> bool:
        words = _WORD.findall(base_form(text))
        return bool(words) and len(words) <= self.rules.greeting_max_words and all(w in self.rules.greeting_words for w in words)

    def task(self, text: str) -> str | None:
        """'tarefa_fora_do_escopo', 'faca_por_mim' ou None. Perguntas de "como/o que é..." sobre o assunto não entram aqui
        ("Como escrever a introdução da minha redação?" é estudo)."""
        t = base_form(text)
        if _HOW.match(t):
            return None
        for p in self.rules.off_tasks:
            if p.regex.search(t):
                return "tarefa_fora_do_escopo"
        for p in self.rules.do_for_me:
            if p.regex.search(t):
                return "faca_por_mim"
        return None

    def message(self, key: str, topic_name: str | None) -> str:
        msg = self.rules.scope_messages.get(key) or self.rules.scope_messages.get("fora_do_escopo", "")
        return msg.replace("{assunto}", topic_name or "o assunto que você está estudando")
