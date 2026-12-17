"""Leitor da tabela ITENS_PROVA dos microdados do Inep.

Ela diz, para cada prova (CO_PROVA) e posição, qual é o item (CO_ITEM), a
habilidade da Matriz (CO_HABILIDADE), o gabarito e os parâmetros TRI. É daqui
que vem o mapeamento questão -> habilidade: um dado oficial, não uma inferência.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path


def _float(value: str) -> float | None:
    value = (value or "").strip()
    return float(value) if value else None


def _rows(csv_path: str | Path, area: str):
    with open(csv_path, encoding="latin-1", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r["SG_AREA"] == area:
                yield r


def find_co_prova(csv_path: str | Path, area: str, key: dict[int, str]) -> int:
    """Descobre qual CO_PROVA corresponde ao caderno, comparando os gabaritos.

    `key`: {posição: letra | "ANULADA"}. Aceita divergência só nas anuladas.
    Exige exatamente uma prova compatível, para nunca misturar cadernos.
    """
    por_prova: dict[str, dict[int, str]] = defaultdict(dict)
    for r in _rows(csv_path, area):
        por_prova[r["CO_PROVA"]][int(r["CO_POSICAO"])] = r["TX_GABARITO"].strip()
    compativeis = []
    for co, gab in por_prova.items():
        if set(gab) != set(key):
            continue
        if all(key[p] == "ANULADA" or gab[p] == key[p] for p in key):
            compativeis.append(int(co))
    if len(compativeis) != 1:
        raise ValueError(
            f"esperava exatamente 1 prova compatível com o gabarito, achei: {compativeis}"
        )
    return compativeis[0]


def read_items(csv_path: str | Path, area: str, co_prova: int) -> dict[int, dict]:
    """Devolve {posição: dados do item} da prova indicada."""
    out: dict[int, dict] = {}
    for r in _rows(csv_path, area):
        if int(r["CO_PROVA"]) != co_prova:
            continue
        out[int(r["CO_POSICAO"])] = {
            "co_item": int(r["CO_ITEM"]),
            "co_prova": co_prova,
            "habilidade": int(r["CO_HABILIDADE"]),
            "gabarito": r["TX_GABARITO"].strip(),
            "abandonado": r["IN_ITEM_ABAN"].strip() == "1",
            "motivo_abandono": r["TX_MOTIVO_ABAN"].strip() or None,
            "nu_param_a": _float(r["NU_PARAM_A"]),
            "nu_param_b": _float(r["NU_PARAM_B"]),
            "nu_param_c": _float(r["NU_PARAM_C"]),
        }
    return out
