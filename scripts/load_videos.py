"""Carrega config/videos_mt.yaml no banco (exige `revisado_por` e minutagem de quem assistiu).

Uso:  python scripts/load_videos.py [--db CAMINHO] [--file CAMINHO]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tutor import db
from tutor.knowledge.videos import VideoCatalogError, load_videos_file

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--file", default=str(ROOT / "config/videos_mt.yaml"))
    args = ap.parse_args()
    conn = db.connect(args.db)
    db.init_db(conn)
    try:
        n = load_videos_file(conn, args.file, "MT")
    except VideoCatalogError as e:
        raise SystemExit(f"Recusado: {e}")
    print(f"Vídeos carregados: {n}")


if __name__ == "__main__":
    main()
