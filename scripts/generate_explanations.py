"""Gera, na montagem do projeto, as explicações do feedback nível 4 e as verifica.

Uso:
  TUTOR_ENABLE_PROVIDERS=1 DEEPSEEK_API_KEY=... python scripts/generate_explanations.py \\
      --provider deepseek --limit 20 --confirmo-envio [--areas MT,CN,CH,LC]

ATENÇÃO: isto ENVIA o texto de questões do Inep ao provedor escolhido (nenhum dado do aluno).
A licença das provas ainda está "A CONFIRMAR" (FONTES.md); por isso o envio exige --confirmo-envio.
Com um modelo local (ollama), nada sai da máquina. O modelo vai em config/provedores.yaml.
O que não passar na verificação contra o gabarito não é gravado.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from tutor import db, generation
from tutor.providers import ProviderError, build_provider, load_provider_configs

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--config", default=str(ROOT / "config/provedores.yaml"))
    ap.add_argument("--provider", required=True)
    ap.add_argument("--limit", type=int, default=10, help="quantas questões tentar nesta execução")
    ap.add_argument("--areas", default="", help="só estas áreas (MT, CN, CH, LC, separadas por vírgula); vazio = todas")
    ap.add_argument("--confirmo-envio", action="store_true",
                    help="confirmo enviar o texto de questões do Inep ao provedor (ignorado para modelo local)")
    args = ap.parse_args()

    cfgs = load_provider_configs(args.config)
    if args.provider not in cfgs:
        raise SystemExit(f"provedor desconhecido: {args.provider} (opções: {', '.join(cfgs)})")
    cfg = cfgs[args.provider]
    if cfg.tipo == "api" and not args.confirmo_envio:
        raise SystemExit("Recusado: use --confirmo-envio para enviar texto de questões a uma API externa.")
    try:
        provider = build_provider(cfg)
    except ProviderError as e:
        raise SystemExit(f"Recusado: {e}")
    conn = db.connect(args.db)
    db.init_db(conn)
    areas = [x.strip().upper() for x in args.areas.split(",") if x.strip()] or None
    report = generation.run(conn, provider, datetime.now(), limit=args.limit, areas=areas)
    print(json.dumps(report["contagem"], ensure_ascii=False, indent=2))
    for d in report["detalhes"]:
        if d["status"] in ("rejeitada", "erro_provedor"):
            print(f"  questão {d['item_id']}: {d['status']}: {d['motivo']}")


if __name__ == "__main__":
    main()
