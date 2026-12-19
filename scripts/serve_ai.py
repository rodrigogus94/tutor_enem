"""Sobe o serviço local de IA (orquestrador, especialistas por assunto, RAG e respostas salvas).

Uso:
  set DEEPSEEK_API_KEY=...            (a chave do DeepSeek; só no ambiente, nunca em arquivo)
  set TUTOR_AI_TOKEN=...              (segredo compartilhado com o site; gere com: python -c "import secrets;print(secrets.token_hex(24))")
  python scripts/serve_ai.py [--port 8788]

O site (PHP) chama este serviço por 127.0.0.1. Sem a chave do provedor o serviço sobe mesmo assim e responde só com
trechos das fontes (sem IA). O índice por área fica em data/ai/<área>.db e é refeito sozinho quando o conteúdo muda.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--host", default="127.0.0.1", help="mantenha 127.0.0.1: só o site no mesmo computador deve chamar")
    args = ap.parse_args()
    token = os.environ.get("TUTOR_AI_TOKEN", "")
    if len(token) < 16:
        sys.exit("Defina TUTOR_AI_TOKEN (pelo menos 16 caracteres) com o mesmo valor do site. Gere um com:\n"
                 '  python -c "import secrets;print(secrets.token_hex(24))"')
    import uvicorn
    from tutor.ai.service import build_service
    app = build_service(ROOT, token)
    key_ok = bool(os.environ.get("DEEPSEEK_API_KEY"))
    print(f"IA do Tutor Enem em http://{args.host}:{args.port} · DeepSeek: {'chave encontrada' if key_ok else 'SEM CHAVE (só trechos das fontes)'}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
