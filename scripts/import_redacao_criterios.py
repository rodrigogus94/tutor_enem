"""Extrai da Cartilha do Participante (Inep) os níveis de cada competência da redação.

Uso:  python scripts/import_redacao_criterios.py [--pdf data/raw/redacao/cartilha_2022.pdf]
Grava config/redacao_criterios.yaml com o texto oficial e a fonte. Requer o extra `ingest`.
O PDF (e os demais manuais) vêm de https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import yaml

from tutor.ingest.matriz import sha256_file
from tutor.ingest.redacao import build_criteria, read_pdf_pages

ROOT = Path(__file__).resolve().parent.parent
URL = "https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", default=str(ROOT / "data/raw/redacao/cartilha_2022.pdf"))
    ap.add_argument("--out", default=str(ROOT / "config/redacao_criterios.yaml"))
    ap.add_argument("--accessed", default=date.today().isoformat())
    args = ap.parse_args()
    pdf = Path(args.pdf)
    data = {
        "fonte": {
            "document": "Cartilha do Participante: A Redação do Enem 2022 (Inep/MEC)",
            "locator": URL + " (quadros de níveis de cada competência, p. 13 a 25 do PDF, indicadas em `pagina_pdf`)",
            "year": 2022,
            "license": "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte (Inep, ficha técnica, p. 4 do PDF)",
            "accessed_at": args.accessed,
            "file_hash": sha256_file(pdf),
        },
        "escala": {"por_competencia": [0, 40, 80, 120, 160, 200], "total_maximo": 1000},
        "competencias": build_criteria(read_pdf_pages(pdf)),
    }
    Path(args.out).write_text(
        "# Gerado por scripts/import_redacao_criterios.py. Texto oficial do Inep, sem alteração.\n"
        + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")
    print(f"gravado: {args.out}")


if __name__ == "__main__":
    main()
