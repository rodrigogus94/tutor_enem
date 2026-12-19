"""Importa as habilidades de Matemática da Matriz do Enem para o banco local.

Uso:  python scripts/import_matriz.py [--pdf CAMINHO] [--db CAMINHO]

Baixe antes o PDF oficial (ver FONTES.md) para data/raw/. O script não acessa a
internet. Também cria o modelo `config/prerequisitos_mt.yaml` para você preencher
à mão, se ele ainda não existir (nunca sobrescreve).
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from tutor import db
from tutor.ingest.matriz import import_all_skills

ROOT = Path(__file__).resolve().parent.parent

TEMPLATE_HEAD = """\
# Pré-requisitos das habilidades de Matemática (Matriz de Referência do Enem).
#
# PREENCHA À MÃO. Estes pré-requisitos não podem ser gerados por IA (regra do projeto).
# Formato:  H7: [H6]   significa  "para dominar H7, é preciso dominar H6".
# Deixe [] quando a habilidade não depende de outra. Sem ciclos.
# Quando terminar a revisão, escreva seu nome em `revisado_por`: sem isso a carga é recusada.
#
# Para carregar no banco:  python scripts/load_prereqs.py

revisado_por: ""

prerequisitos:
"""


def write_template(conn, path: Path) -> bool:
    if path.exists():
        return False
    lines = [TEMPLATE_HEAD]
    for r in conn.execute("SELECT codigo, competencia, descricao FROM skills WHERE area='MT' ORDER BY id"):
        desc = r["descricao"] if len(r["descricao"]) <= 90 else r["descricao"][:87] + "..."
        lines.append(f"  {r['codigo']}: []   # C{r['competencia']}: {desc}\n")
    path.write_text("".join(lines), encoding="utf-8")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", default=str(ROOT / "data/raw/enem_matriz_de_referencia_v1.pdf"))
    ap.add_argument("--db", default=str(ROOT / "data/db/tutor.db"))
    args = ap.parse_args()

    pdf = Path(args.pdf)
    if not pdf.exists():
        raise SystemExit(f"PDF não encontrado: {pdf}. Veja FONTES.md para o link oficial.")
    conn = db.connect(args.db)
    db.init_db(conn)
    counts = import_all_skills(conn, pdf, accessed_at=date.today().isoformat())
    n = counts["MT"]
    print("habilidades por área:", counts)
    print(f"Habilidades de Matemática no banco: {n}")
    tpl = ROOT / "config" / "prerequisitos_mt.yaml"
    if write_template(conn, tpl):
        print(f"Modelo de pré-requisitos criado: {tpl}")
    else:
        print(f"Modelo de pré-requisitos já existe (não alterado): {tpl}")


if __name__ == "__main__":
    main()
