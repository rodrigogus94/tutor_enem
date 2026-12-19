"""Roteador de especialistas: diz de qual área e de qual assunto é um texto (pergunta, título de vídeo, enunciado).

IA leve, de CPU, sem modelo de linguagem e sem dependências: TF-IDF com palavras e pares de palavras, comparado
com o centroide de cada assunto e com o trecho mais parecido (kNN de 1 vizinho). O treino usa só o texto de apoio e a
descrição dos assuntos; os títulos dos vídeos ficam fora, para servir de teste independente (ver `eval/eval_ai.py`).
Um assunto vira o "especialista" que responde; se a confiança for baixa, o orquestrador pergunta ao aluno.
"""
from __future__ import annotations

from dataclasses import dataclass

from tutor.ai.corpus import Corpus
from tutor.ai.textutil import Idf, centroid, cosine, features


@dataclass(frozen=True)
class Route:
    area: str
    topic: str
    score: float
    margin: float            # diferença para o segundo colocado (de outro assunto)
    ranking: tuple[tuple[str, str, float], ...]


class Router:
    def __init__(self, corpus: Corpus, *, centroid_weight: float = 0.5, exclude_kinds: tuple[str, ...] = ("aulas",)) -> None:
        self.w = centroid_weight
        train = [c for c in corpus.chunks if c.kind not in exclude_kinds]
        feats = [features(f"{c.topic_name} {c.title} {c.text}") for c in train]
        self.idf = Idf.fit(feats)
        vecs = [self.idf.vector(f) for f in feats]
        by_topic: dict[tuple[str, str], list[dict[str, float]]] = {}
        for c, v in zip(train, vecs):
            by_topic.setdefault((c.area, c.topic), []).append(v)
        self.cent = {k: centroid(v) for k, v in by_topic.items()}
        self.members = by_topic

    def rank(self, text: str) -> list[tuple[str, str, float]]:
        q = self.idf.vector(features(text, query=True))
        out = []
        for key, cen in self.cent.items():
            knn = max(cosine(q, m) for m in self.members[key])
            out.append((key[0], key[1], self.w * cosine(q, cen) + (1 - self.w) * knn))
        return sorted(out, key=lambda x: -x[2])

    def route(self, text: str) -> Route:
        ranking = self.rank(text)
        (a, t, s) = ranking[0]
        margin = s - ranking[1][2] if len(ranking) > 1 else s
        return Route(a, t, round(s, 4), round(margin, 4), tuple((x, y, round(z, 4)) for x, y, z in ranking[:3]))

    def route_area(self, text: str) -> str:
        scores: dict[str, float] = {}
        for a, _t, s in self.rank(text):
            scores[a] = max(scores.get(a, 0.0), s)
        return max(scores, key=scores.get)
