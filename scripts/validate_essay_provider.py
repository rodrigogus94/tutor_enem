"""Valida um provedor para dar NOTA de redação, comparando com notas oficiais do Inep.

Uso:
  TUTOR_ENABLE_PROVIDERS=1 DEEPSEEK_API_KEY=... python scripts/validate_essay_provider.py \\
      --provider deepseek --dataset data/redacao_validacao.yaml --confirmo-envio

O arquivo do conjunto de validação (fica em data/, fora do Git) é uma lista:
  - texto: "..."
    notas: {1: 160, 2: 160, 3: 120, 4: 160, 5: 160}     # notas oficiais por competência
    motivadores: "..."                                 # opcional
Regras (config/limiares.yaml, seção redacao): mínimo de redações, notas totais variadas (só
redações nota 1.000 não servem) e erro médio por competência dentro do limite. Só então o
provedor ganha `validado_redacao = 1` e o app passa a mostrar a nota. Sem validação, só o feedback.
ATENÇÃO: isto envia os textos do conjunto ao provedor (API externa); use --confirmo-envio.
A Cartilha do Participante só traz redações nota 1.000: complete com redações de outras notas oficiais.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from tutor import db
from tutor.config import load_thresholds
from tutor.essay import load_criteria, load_guidance, validate_provider
from tutor.providers import ProviderError, build_provider, load_provider_configs

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    ap.add_argument("--provider", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--confirmo-envio", action="store_true")
    args = ap.parse_args()

    cfgs = load_provider_configs(ROOT / "config/provedores.yaml")
    if args.provider not in cfgs:
        raise SystemExit(f"provedor desconhecido: {args.provider}")
    cfg = cfgs[args.provider]
    if cfg.tipo == "api" and not args.confirmo_envio:
        raise SystemExit("Recusado: use --confirmo-envio para enviar os textos a uma API externa.")
    try:
        provider = build_provider(cfg)
    except ProviderError as e:
        raise SystemExit(f"Recusado: {e}")
    dataset = yaml.safe_load(Path(args.dataset).read_text(encoding="utf-8")) or []
    conn = db.connect(args.db)
    db.init_db(conn)
    thr = load_thresholds(ROOT / "config/limiares.yaml")
    result = validate_provider(conn, provider, load_criteria(ROOT / "config/redacao_criterios.yaml"),
                               dataset, thr.redacao, consent=args.confirmo_envio,
                               guidance=load_guidance(ROOT / "config/redacao_orientacoes.yaml"))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("\nProvedor VALIDADO para nota." if result["aprovado"] else "\nProvedor NÃO validado: só feedback, sem nota.")


if __name__ == "__main__":
    main()
