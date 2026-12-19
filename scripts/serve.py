"""Sobe a interface web local.

Uso:  python scripts/serve.py [--port 8000] [--demo]
O modo demonstração também liga com a variável de ambiente DEMO_MODE=1.
Escuta só em 127.0.0.1 por padrão (uso local); não grava nada em disco no modo demo.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    import uvicorn

    from tutor.web.app import create_app

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=os.environ.get("TUTOR_DB", str(ROOT / "data/db/tutor.db")))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--sem-imagens", action="store_true",
                    help="não serve imagens de questões; mostra o link da prova no site do Inep (ou DEMO_NO_IMAGES=1)")
    args = ap.parse_args()
    demo = args.demo or os.environ.get("DEMO_MODE", "").lower() in ("1", "true", "sim")
    if not demo:   # uso local: o menu do app leva de volta ao site de estudos (site\iniciar.cmd usa a porta 8080); mude com TUTOR_SITE_URL
        os.environ.setdefault("TUTOR_SITE_URL", "http://127.0.0.1:8080/")
    uvicorn.run(create_app(db_path=args.db, demo=demo, no_images=True if args.sem_imagens else None), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
