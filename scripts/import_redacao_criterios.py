"""Extrai da Cartilha do Participante (Inep) os critérios e as orientações da redação.

Uso:  python scripts/import_redacao_criterios.py [--pdf data/raw/redacao/cartilha_2022.pdf]
Grava config/redacao_criterios.yaml (níveis) e config/redacao_orientacoes.yaml (explicações por competência,
situações de nota zero e regras citadas), com o texto oficial e a fonte. Requer o extra `ingest`.
O PDF (e os demais manuais) vêm de https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import yaml

from tutor.ingest.matriz import sha256_file
from tutor.ingest.redacao import build_criteria, find_rules, parse_guidance, parse_levels, parse_zero_situations, read_pdf_pages

ROOT = Path(__file__).resolve().parent.parent
URL = "https://download.inep.gov.br/download/enem/cartilha_do_participante_enem_2022.pdf"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", default=str(ROOT / "data/raw/redacao/cartilha_2022.pdf"))
    ap.add_argument("--out", default=str(ROOT / "config/redacao_criterios.yaml"))
    ap.add_argument("--accessed", default=date.today().isoformat())
    args = ap.parse_args()
    pdf = Path(args.pdf)
    pages = read_pdf_pages(pdf)
    fonte = {
        "document": "Cartilha do Participante: A Redação do Enem 2022 (Inep/MEC)",
        "locator": URL,
        "year": 2022,
        "license": "É permitida a reprodução total ou parcial desta publicação, desde que citada a fonte (Inep, ficha técnica, p. 4 do PDF)",
        "accessed_at": args.accessed,
        "file_hash": sha256_file(pdf),
    }
    header = "# Gerado por scripts/import_redacao_criterios.py. Texto oficial do Inep, sem alteração." + chr(10)
    dump = lambda d: yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=100)
    criteria = {
        "fonte": {**fonte, "locator": URL + " (quadros de níveis de cada competência, p. 13 a 25 do PDF, indicadas em `pagina_pdf`)"},
        "escala": {"por_competencia": [0, 40, 80, 120, 160, 200], "total_maximo": 1000},
        "competencias": build_criteria(pages),
    }
    Path(args.out).write_text(header + dump(criteria), encoding="utf-8")
    guidance = {
        "fonte": {**fonte, "locator": URL + " (seções 1.1 a 1.5, p. 11 a 25 do PDF; lista de nota zero na p. 8; páginas em `pagina_pdf`)"},
        "situacoes_nota_zero": parse_zero_situations(pages),
        "regras": find_rules(pages),
        "competencias": {str(n): v for n, v in parse_guidance(pages, parse_levels(pages)).items()},
    }
    out2 = Path(args.out).with_name("redacao_orientacoes.yaml")
    out2.write_text(header + dump(guidance), encoding="utf-8")
    print(f"gravado: {args.out} e {out2}")


if __name__ == "__main__":
    main()
