"""Gera a lista de revisão dos vídeos do site (`site/testes/revisao-videos.md`) a partir de `config/site_conteudo.yaml`.

Uso: python scripts/export_site_review.py [--content config/site_conteudo.yaml] [--out site/testes/revisao-videos.md]

A lista é para uma pessoa assistir a cada vídeo e anotar. Nada é decidido aqui: `revisada: true` só entra no
arquivo de conteúdo quando você mesmo o escrever (com `revisado_por`).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tutor.site_seed import AREAS, load_content  # noqa: E402


def build(content: dict) -> str:
    nomes = {slug: nome for slug, nome, _ in AREAS}
    n = sum(len(s.get("aulas") or []) for a in content["areas"] for s in a.get("assuntos") or [])
    out = [
        "# Revisão dos vídeos do site de aulas",
        "",
        f"Arquivo gerado por `python scripts/export_site_seed.py`-irmão `scripts/export_site_review.py` a partir de "
        f"`config/site_conteudo.yaml` (conferência no YouTube em {content.get('verificado_em', '?')}). **{n} vídeos.**",
        "",
        "Como usar: abra o link, assista (pelo menos o começo e o meio), e marque as colunas. Se aprovar, no "
        "`config/site_conteudo.yaml` ponha `revisada: true`, `revisado_por: <seu nome>` e a `duracao_min`; depois "
        "`python scripts/export_site_seed.py` e recrie o banco do site. Se reprovar, troque o `youtube:` por outro vídeo do assunto.",
        "",
        "Critérios: **(1)** o vídeo ensina o assunto em que está; **(2)** o conteúdo está correto; **(3)** serve para o Enem "
        "(nível, exemplos, atual); **(4)** áudio e imagem aceitáveis. Anote a duração em minutos.",
        "",
    ]
    for area in content["areas"]:
        out += [f"## {nomes[area['slug']]}", ""]
        for s in area.get("assuntos") or []:
            hab = ", ".join(s.get("habilidades") or [])
            out += [f"### {s['nome']}", "", f"_{s['descricao']}_" + (f" Habilidades sugeridas: {hab}." if hab else ""), "",
                    "| Aula | Canal | Link | Assistiu | Assunto certo | Conteúdo certo | Serve p/ Enem | Min | Obs. |",
                    "|---|---|---|---|---|---|---|---|---|"]
            for a in s["aulas"]:
                out.append(f"| {a['titulo']} | {a['canal']} | https://www.youtube.com/watch?v={a['youtube']} "
                           "| [ ] | [ ] | [ ] | [ ] |  |  |")
            out.append("")
    return "\n".join(out).replace("`python scripts/export_site_seed.py`-irmão ", "") + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", default=str(ROOT / "config" / "site_conteudo.yaml"))
    ap.add_argument("--out", default=str(ROOT / "site" / "testes" / "revisao-videos.md"))
    args = ap.parse_args()
    Path(args.out).write_text(build(load_content(args.content)), encoding="utf-8")
    print(f"escrito: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
