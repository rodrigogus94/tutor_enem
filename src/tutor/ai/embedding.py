"""Embeddings densos opcionais (modelo local via Ollama, ex.: BGE-M3 ou multilingual-e5).

Desligado por padrão (`embeddings.modelo` vazio em config/ai.yaml): a recuperação usa palavras (FTS5) e TF-IDF. Com um
modelo configurado, os vetores entram como terceiro ranking da fusão (RRF). Se o Ollama cair, a busca segue sem eles.
"""
from __future__ import annotations

from tutor.providers import ProviderError, Transport, http_transport


class OllamaEmbedder:
    def __init__(self, model: str, url: str, transport: Transport = http_transport) -> None:
        if not model.strip():
            raise ProviderError("embeddings: informe o modelo em config/ai.yaml")
        self.model, self.url, self._transport = model, url, transport
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        data = self._transport(self.url, {}, {"model": self.model, "input": texts}, 120.0)
        try:
            vectors = data["embeddings"]
            if len(vectors) != len(texts) or not all(isinstance(v, list) and v for v in vectors):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ProviderError("resposta fora do formato esperado (embeddings)") from None
        return [[float(x) for x in v] for v in vectors]


def build_embedder(model: str, url: str):
    return OllamaEmbedder(model, url) if model.strip() else None
