"""Mostra e grava o plano de estudo de 7 dias.

Uso:
  python scripts/plan.py                 # plano a partir de hoje (grava em study_plan)
  python scripts/plan.py --amanha        # fim do dia: fecha hoje e replaneja de amanhã em diante
  python scripts/plan.py --so-mostrar    # calcula sem gravar
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from tutor import db
from tutor.agenda import build_plan, replan
from tutor.config import load_thresholds

ROOT = Path(__file__).resolve().parent.parent
NOMES = {"revisao": "revisão", "explicacao": "explicação", "reforco": "reforço", "pratica": "prática"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--config", default=str(ROOT / "config/limiares.yaml"))
    ap.add_argument("--amanha", action="store_true", help="replaneja a partir de amanhã")
    ap.add_argument("--so-mostrar", action="store_true", help="não grava")
    args = ap.parse_args()

    conn = db.connect(args.db)
    db.init_db(conn)
    thr = load_thresholds(args.config)
    start = date.today() + timedelta(days=1 if args.amanha else 0)
    plan = build_plan(conn, thr, start) if args.so_mostrar else replan(conn, thr, start)

    for d in plan["dias"]:
        print(f"\n{d['data']}  {d['questoes']} questões, ~{d['minutos']} min")
        if d["revisoes"]:
            print(f"  revisão do caderno de erros: {len(d['revisoes'])}")
        for e in d["entradas"]:
            print(f"  {NOMES[e['tipo']]:<11} {e['skill']:<7} {e['quantidade']:>2}  ({e['duracao_min']} min)")
    if plan["adiadas"]:
        print(f"\nAtenção: {len(plan['adiadas'])} revisões vencidas ficaram fora do horizonte "
              f"(teto de {thr.agenda.fracao_max_revisao:.0%} do dia). Entram nos próximos planos.")
    print("\n(plano não gravado)" if args.so_mostrar else "\nPlano gravado em study_plan.")


if __name__ == "__main__":
    main()
