"""Gera site/database/semente.json a partir de config/site_conteudo.yaml e do banco do projeto.

Uso:  python scripts/export_site_seed.py [--content ...] [--db ...] [--out ...]
Depois, para (re)criar o banco do site:  php site/database/instalar.php
Recusa gerar se algo estiver errado (vídeo inválido, habilidade inexistente, vídeo repetido...).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tutor import db
from tutor.essay import load_criteria
from tutor.site_seed import SiteContentError, build_seed, load_content, write_seed

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--content", default=str(ROOT / "config/site_conteudo.yaml"))
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--criteria", default=str(ROOT / "config/redacao_criterios.yaml"))
    ap.add_argument("--textos", default=str(ROOT / "config/site_textos"), help="pasta com um texto de apoio por assunto: <area>/<assunto>.md")
    ap.add_argument("--out", default=str(ROOT / "site/database/semente.json"))
    args = ap.parse_args()
    if not Path(args.db).is_file():
        raise SystemExit(f"banco não encontrado: {args.db}. Monte-o antes (README, 'Montar o banco local').")
    conn = db.connect(args.db)
    criteria = load_criteria(args.criteria)
    titles = {n: v["titulo"] for n, v in criteria.competencias.items()}
    try:
        seed = build_seed(conn, load_content(args.content), titles, textos_dir=Path(args.textos))
    except SiteContentError as e:
        raise SystemExit("Conteúdo recusado:\n  - " + "\n  - ".join(e.errors))
    out = write_seed(seed, args.out)
    print(f"{out}: {len(seed['areas'])} áreas, {len(seed['assuntos'])} assuntos, {len(seed['aulas'])} aulas, "
          f"{len(seed['habilidades'])} habilidades da Matriz")


if __name__ == "__main__":
    main()
