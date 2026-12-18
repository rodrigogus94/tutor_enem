"""Calcula, a partir dos microdados do Inep, a distribuição das alternativas e a taxa de acerto de cada questão.

Uso:  python scripts/fetch_results.py --year 2023        # lê o CSV de resultados em fluxo (~400 MB baixados)
      python scripts/fetch_results.py --year 2023 --so-importar   # só grava no banco, a partir do resumo salvo

O arquivo de resultados tem ~1,7 GB; ele NÃO é salvo: é lido em fluxo do ZIP remoto e só os totais por
prova e questão ficam em data/raw/resultados_ANO.json (sem dados de participantes). Requer internet e
2025 usa compressão Deflate64 e precisa do extra `ingest` (inflate64). O app em execução nunca usa este script.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

from tutor import db
from tutor.ingest import results

ROOT = Path(__file__).resolve().parent.parent
ZIP = "https://download.inep.gov.br/microdados/microdados_enem_{year}.zip"
# nome do CSV de resultados dentro do ZIP de cada ano (conferido por listagem do ZIP)
CSV = {2020: "MICRODADOS_ENEM_2020.csv", 2021: "MICRODADOS_ENEM_2021.csv", 2022: "MICRODADOS_ENEM_2022.csv",
       2023: "MICRODADOS_ENEM_2023.csv", 2024: "RESULTADOS_2024.csv", 2025: "RESULTADOS_2025.csv"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--so-importar", action="store_true")
    args = ap.parse_args()
    summary = ROOT / "data" / "raw" / f"resultados_{args.year}.json"

    conn = db.connect(args.db)
    db.init_db(conn)
    rows = conn.execute("SELECT co_prova, MIN(numero_questao) first FROM items WHERE ano=? AND area='MT' GROUP BY co_prova",
                        (args.year,)).fetchall()
    if not rows:
        raise SystemExit(f"não há questões de {args.year} no banco")
    wanted = {r["co_prova"]: r["first"] for r in rows}

    if not args.so_importar:
        if args.year not in CSV:
            raise SystemExit(f"ano {args.year} sem leitura configurada")
        t0 = time.time()

        def progress(n: int, fetched: int) -> None:
            print(f"  {n:>9,} linhas | {fetched / 2**20:6.0f} MB baixados | {time.time() - t0:5.0f} s", flush=True)

        data = results.stream_year(ZIP.format(year=args.year), CSV[args.year], wanted, progress)
        summary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"resumo salvo em {summary} ({data['linhas']:,} linhas lidas em {time.time() - t0:.0f} s)")
    data = json.loads(summary.read_text(encoding="utf-8"))
    print(results.import_stats(conn, args.year, data, accessed_at=date.today().isoformat()))


if __name__ == "__main__":
    main()
