"""Exporta, do banco local do app Python, os dados do feedback das questões para o site.

Lê (somente leitura) data/db/tutor.db e grava feedback_questoes.json com, por questão:
  - taxa_acerto: acerto nacional no Enem (0 a 1), de items.taxa_acerto_inep
  - distribuicao_pct: % de participantes por alternativa (A..E e BRANCO), de item_alt_stats
  - explicacao_correta: por que a alternativa do gabarito está certa (explanations, origem 'gerada')
  - explicacoes_erradas: por que cada alternativa errada está errada (alt_explanations, origem 'gerada')
  - rotulo: aviso de origem da explicação (gerada por IA, revisada ou não)

A chave de ligação com o site é (ano, area, numero). Nada é alterado no banco de origem.

Uso (na pasta do projeto original):
    python exportar_feedback_questoes.py
    python exportar_feedback_questoes.py --db data/db/tutor.db --saida feedback_questoes.json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ALTERNATIVAS = ("A", "B", "C", "D", "E", "BRANCO")


def rotulo(modelo: str | None, revisada: int) -> str:
    # Mesmo texto que o app usa em tutor.generation.label
    return (f"Explicação gerada por IA ({modelo}) a partir do gabarito oficial e verificada contra ele; "
            + ("revisada por uma pessoa." if revisada else "ainda não revisada por uma pessoa."))


def exportar(caminho_db: Path) -> tuple[list[dict], dict]:
    if not caminho_db.is_file():
        sys.exit(f"Banco não encontrado: {caminho_db}")
    # Abre em modo somente leitura: o script não consegue alterar o banco do app.
    con = sqlite3.connect(f"file:{caminho_db.resolve().as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    dist: dict[int, dict[str, int]] = {}
    for r in con.execute("SELECT item_id, alternativa, n FROM item_alt_stats"):
        dist.setdefault(r["item_id"], {})[r["alternativa"]] = r["n"]

    certa: dict[int, sqlite3.Row] = {}
    for r in con.execute("SELECT item_id, texto, modelo, revisada FROM explanations"
                         " WHERE origem='gerada' AND item_id IS NOT NULL"):
        certa[r["item_id"]] = r

    erradas: dict[int, dict[str, str]] = {}
    for r in con.execute("SELECT item_id, alternativa, texto FROM alt_explanations WHERE origem='gerada'"):
        erradas.setdefault(r["item_id"], {})[r["alternativa"]] = r["texto"]

    saida: list[dict] = []
    cont = {"questoes_no_banco": 0, "com_taxa": 0, "com_distribuicao": 0, "com_explicacao": 0, "exportadas": 0}
    for it in con.execute("SELECT id, area, ano, numero_questao, taxa_acerto_inep FROM items"
                          " ORDER BY ano, area, numero_questao"):
        cont["questoes_no_banco"] += 1
        reg: dict = {"ano": it["ano"], "area": it["area"], "numero": it["numero_questao"]}
        if it["taxa_acerto_inep"] is not None:
            reg["taxa_acerto"] = round(float(it["taxa_acerto_inep"]), 4)
            cont["com_taxa"] += 1
        d = dist.get(it["id"])
        total = sum(d.values()) if d else 0
        if total:
            reg["distribuicao_pct"] = {k: round(100.0 * d.get(k, 0) / total, 1) for k in ALTERNATIVAS if k in d}
            cont["com_distribuicao"] += 1
        c = certa.get(it["id"])
        if c is not None:
            reg["explicacao_correta"] = c["texto"]
            reg["rotulo"] = rotulo(c["modelo"], c["revisada"])
            reg["explicacoes_erradas"] = erradas.get(it["id"], {})
            cont["com_explicacao"] += 1
        if len(reg) > 3:  # só exporta se tiver algo além da chave
            saida.append(reg)
            cont["exportadas"] += 1
    con.close()
    return saida, cont


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="data/db/tutor.db", help="banco do app Python (padrão: data/db/tutor.db)")
    ap.add_argument("--saida", default="feedback_questoes.json")
    a = ap.parse_args()
    dados, cont = exportar(Path(a.db))
    Path(a.saida).write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Gravado {a.saida} ({Path(a.saida).stat().st_size / 1024:.0f} KB)")
    for k, v in cont.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
