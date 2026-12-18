"""Gera um banco para hospedagem pública, sem texto nem imagem de questões (D27).

Uso:  python scripts/build_demo_db.py [--src data/db/tutor.db] [--out data/db/demo.db]
Depois: DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py
O arquivo gerado fica em data/ (fora do Git). A licença das provas ainda não foi confirmada pelo Inep
(projeto/08-relatorios/pesquisa-licenca.md); este banco existe para que a demo não precise delas.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tutor.demo import build_public_db

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--out", default=str(ROOT / "data/db/demo.db"))
    args = ap.parse_args()
    print(build_public_db(args.src, args.out))


if __name__ == "__main__":
    main()
