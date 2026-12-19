"""Refaz o índice de busca (RAG) de cada área a partir do conteúdo do site. Não chama nenhuma API.

Uso: python scripts/build_ai_index.py
Cria/atualiza data/ai/<área>.db (trechos, busca por palavras e vetores TF-IDF). As respostas salvas ficam; as de uma
versão antiga do conteúdo deixam de valer sozinhas.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tutor.ai.orchestrator import build_orchestrator  # noqa: E402


def main() -> None:
    orch = build_orchestrator(ROOT, rebuild=True)
    print(f"conteúdo {orch.corpus.version}: {len(orch.corpus.topics)} assuntos, {len(orch.corpus.chunks)} trechos")
    for area, store in orch.stores.items():
        s = store.stats()
        print(f"  {area:11s} {s['trechos']:4d} trechos · {s['respostas_salvas']} respostas salvas")


if __name__ == "__main__":
    main()
