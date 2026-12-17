"""Importa as questões de Matemática de uma prova do Inep para o banco local.

Uso:  python scripts/import_exam.py --year 2023
Pré-requisitos: scripts/fetch_inep.py e scripts/import_matriz.py já executados.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from tutor import db
from tutor.ingest.exam import import_exam

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", type=int, default=2023)
    ap.add_argument("--caderno", default="CD5")
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    args = ap.parse_args()

    raw = ROOT / "data" / "raw"
    conn = db.connect(args.db)
    db.init_db(conn)
    report = import_exam(
        conn,
        year=args.year,
        day_pdf=raw / f"{args.year}_PV_impresso_D2_{args.caderno}.pdf",
        key_pdf=raw / f"{args.year}_GB_impresso_D2_{args.caderno}.pdf",
        items_csv=raw / f"microdados_{args.year}" / f"ITENS_PROVA_{args.year}.csv",
        area="MT", first=136, last=180,
        image_dir=ROOT / "data" / "images",
        accessed_at=date.today().isoformat(),
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
