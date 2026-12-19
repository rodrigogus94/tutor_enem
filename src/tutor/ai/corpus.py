"""Corpus dos especialistas: o conteúdo do site (assuntos, textos de apoio e aulas) em trechos pesquisáveis.

Cada assunto vira um conjunto de trechos com fonte. Os trechos de **texto de apoio** são os mesmos que o aluno lê
no site (`config/site_textos/`); a lista de videoaulas entra no índice de busca, mas fica fora do treino do roteador
(assim os títulos dos vídeos servem de teste independente do roteador).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

AREA_NAMES = {"matematica": "Matemática", "linguagens": "Linguagens", "natureza": "Ciências da Natureza",
              "humanas": "Ciências Humanas", "redacao": "Redação"}
MAX_CHUNK = 900


@dataclass(frozen=True)
class Chunk:
    area: str
    topic: str           # slug do assunto
    topic_name: str
    title: str
    text: str
    source: str          # de onde vem o trecho (para citar)
    order: int
    kind: str = "texto"  # 'visao' | 'texto' | 'aulas'


@dataclass
class Topic:
    area: str
    slug: str
    name: str
    description: str
    skills: list[str] = field(default_factory=list)
    videos: list[str] = field(default_factory=list)


@dataclass
class Corpus:
    topics: list[Topic]
    chunks: list[Chunk]
    version: str

    def topic(self, area: str, slug: str) -> Topic | None:
        return next((t for t in self.topics if t.area == area and t.slug == slug), None)

    def areas(self) -> list[str]:
        return list(dict.fromkeys(t.area for t in self.topics))

    def topics_by_skill(self, skill_code: str) -> list[Topic]:
        return [t for t in self.topics if skill_code in t.skills]


def _split_markdown(text: str) -> list[tuple[str, str]]:
    """Divide em (título, corpo) pelos cabeçalhos `## `. O que vem antes do primeiro vira "Introdução"."""
    parts, title, buf = [], "Introdução", []
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            if "".join(buf).strip():
                parts.append((title, "\n".join(buf).strip()))
            title, buf = line[3:].strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        parts.append((title, "\n".join(buf).strip()))
    return parts


def _clean(md: str) -> str:
    md = re.sub(r"\*\*(.+?)\*\*", r"\1", md)
    md = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", md)
    md = re.sub(r"^> ?", "", md, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", md).strip()


def _windows(text: str) -> list[str]:
    """Quebra corpo longo por parágrafos, em janelas de até MAX_CHUNK caracteres."""
    if len(text) <= MAX_CHUNK:
        return [text]
    out, cur = [], ""
    for para in text.split("\n\n"):
        if cur and len(cur) + len(para) + 2 > MAX_CHUNK:
            out.append(cur)
            cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        out.append(cur)
    return out


def load_corpus(content_path: str | Path, texts_dir: str | Path, skills_text: dict[str, str] | None = None) -> Corpus:
    """Lê `config/site_conteudo.yaml` e `config/site_textos/<área>/<assunto>.md`.

    `skills_text` (opcional): código da habilidade ("H3") -> texto da Matriz, para incluir no trecho de visão geral.
    """
    data = yaml.safe_load(Path(content_path).read_text(encoding="utf-8"))
    texts_dir = Path(texts_dir)
    topics, chunks = [], []
    for area in data["areas"]:
        a_slug = area["slug"]
        for idx, s in enumerate(area["assuntos"], 1):
            skills = list(s.get("habilidades") or [])
            videos = [a.get("titulo_video") or a["titulo"] for a in s.get("aulas", [])]
            topic = Topic(a_slug, s["slug"], s["nome"], s["descricao"], skills, videos)
            topics.append(topic)
            overview = f"{s['nome']}. {s['descricao']}"
            if skills and skills_text:
                overview += " Habilidades da Matriz de Referência: " + " ".join(
                    f"{c}: {skills_text[c]}" for c in skills if c in skills_text)
            chunks.append(Chunk(a_slug, s["slug"], s["nome"], "Visão geral", overview,
                                f"Visão geral do assunto «{s['nome']}»", 0, "visao"))
            path = texts_dir / a_slug / f"{s['slug']}.md"
            if path.is_file():
                order = 1
                for title, body in _split_markdown(path.read_text(encoding="utf-8")):
                    for piece in _windows(_clean(body)):
                        chunks.append(Chunk(a_slug, s["slug"], s["nome"], title, piece,
                                            f"Texto de apoio · {s['nome']} · {title}", order))
                        order += 1
            if videos:
                chunks.append(Chunk(a_slug, s["slug"], s["nome"], "Videoaulas",
                                    "Videoaulas deste assunto: " + "; ".join(videos) + ".",
                                    f"Videoaulas do assunto «{s['nome']}»", 99, "aulas"))
    digest = hashlib.sha256(json.dumps([(c.area, c.topic, c.title, c.text) for c in chunks],
                                       ensure_ascii=False).encode()).hexdigest()[:12]
    return Corpus(topics, chunks, digest)
