"""Carrega config/prerequisitos_mt.yaml no banco (exige `revisado_por` preenchido).

Uso:  python scripts/load_prereqs.py [--db CAMINHO] [--file CAMINHO]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tutor import db
from tutor.knowledge.prereqs import PrereqError, load_prereqs_file

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--file", default=str(ROOT / "config/prerequisitos_mt.yaml"))
    args = ap.parse_args()
    conn = db.connect(args.db)
    db.init_db(conn)
    try:
        n = load_prereqs_file(conn, args.file, "MT")
    except PrereqError as e:
        raise SystemExit(f"Recusado: {e}")
    print(f"Pré-requisitos carregados: {n}")


if __name__ == "__main__":
    main()
