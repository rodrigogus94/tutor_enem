"""Importa as questões de uma prova do Inep para o banco local, por área (D41: antes só Matemática).

Uso:  python scripts/import_exam.py --year 2023 [--area MT|LC|CH|CN|todas]
      python scripts/import_exam.py --year todos --area todas      (2020 a 2025, as quatro áreas)
Pré-requisitos: scripts/fetch_inep.py (com --dia1-caderno CD2 para Linguagens e Humanas) e scripts/import_matriz.py já executados.

Onde cada área está: Dia 1 = Linguagens (1 a 45) e Ciências Humanas (46 a 90); Dia 2 = Ciências da Natureza (91 a 135) e Matemática
(136 a 180). Em Linguagens as questões 1 a 5 têm versão em inglês e em espanhol (a pessoa escolhe uma língua); ficam de fora, porque
a escolha mudaria a questão: entram as questões 6 a 45.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from tutor import db
from tutor.ingest.exam import import_exam

ROOT = Path(__file__).resolve().parent.parent
YEARS = (2020, 2021, 2022, 2023, 2024, 2025)
AREAS = {"LC": (1, 6, 45), "CH": (1, 46, 90), "CN": (2, 91, 135), "MT": (2, 136, 180)}      # área: (dia, primeira, última)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", default="2023", help="ano ou 'todos'")
    ap.add_argument("--area", default="MT", help="LC, CH, CN, MT ou 'todas'")
    ap.add_argument("--caderno", default="CD5", help="caderno do Dia 2")
    ap.add_argument("--dia1-caderno", default="CD2", help="caderno do Dia 1")
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    args = ap.parse_args()

    raw = ROOT / "data" / "raw"
    conn = db.connect(args.db)
    db.init_db(conn)
    years = YEARS if args.year == "todos" else (int(args.year),)
    areas = list(AREAS) if args.area.lower() == "todas" else [args.area.upper()]
    failures = []
    for year in years:
        for area in areas:
            day, first, last = AREAS[area]
            cad = args.dia1_caderno if day == 1 else args.caderno
            try:
                report = import_exam(
                    conn, year=year,
                    day_pdf=raw / f"{year}_PV_impresso_D{day}_{cad}.pdf",
                    key_pdf=raw / f"{year}_GB_impresso_D{day}_{cad}.pdf",
                    items_csv=raw / f"microdados_{year}" / f"ITENS_PROVA_{year}.csv",
                    area=area, first=first, last=last, image_dir=ROOT / "data" / "images",
                    accessed_at=date.today().isoformat(), day=day)
                print(year, area, json.dumps(report, ensure_ascii=False))
            except Exception as e:                     # um ano com problema não impede os outros; o resumo mostra
                failures.append((year, area, f"{type(e).__name__}: {e}"))
                print(year, area, "FALHOU:", e)
    for f in failures:
        print("falhou:", *f)
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
