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


def find_co_prova(
    csv_path: str | Path, area: str, key: dict[int, str], color: str | None = None
) -> int:
    """Descobre qual CO_PROVA corresponde ao caderno, comparando os gabaritos.

    `key`: {posição: letra | "ANULADA"}. Aceita divergência só nas anuladas.
    `color`: cor do caderno (por exemplo "Amarelo"), lida do PDF; descarta as versões
    adaptadas (outra cor), que podem trazer itens diferentes com o mesmo gabarito.
    Versões da mesma prova (ampliada, Libras, reaplicação) repetem as mesmas questões
    com códigos de prova diferentes: isso não é ambiguidade, desde que o item de cada
    posição seja o mesmo. Se o gabarito servir a provas com itens DIFERENTES, para.
    """
    por_prova: dict[str, dict[int, tuple[str, str, str]]] = defaultdict(dict)
    for r in _rows(csv_path, area):
        if color and not r["TX_COR"].strip().casefold().startswith(color.strip().casefold()[:4]):
            continue
        if int(r["CO_POSICAO"]) not in key:          # fora do intervalo pedido (por exemplo, as 5 de língua estrangeira em LC)
            continue
        por_prova[r["CO_PROVA"]][int(r["CO_POSICAO"])] = (
            r["TX_GABARITO"].strip(), r["CO_ITEM"], r["CO_HABILIDADE"],
        )
    compativeis = []
    for co, rows in por_prova.items():
        if set(rows) != set(key):
            continue
        if all(key[p] == "ANULADA" or rows[p][0] == key[p] for p in key):
            compativeis.append(co)
    if not compativeis:
        raise ValueError("nenhuma prova da tabela corresponde ao gabarito do PDF")
    itens = {tuple((p, por_prova[co][p][1], por_prova[co][p][2]) for p in sorted(key)) for co in compativeis}
    if len(itens) != 1:
        raise ValueError(
            f"o gabarito corresponde a provas com itens diferentes: {sorted(map(int, compativeis))}"
        )
    return min(int(c) for c in compativeis)


def read_items(csv_path: str | Path, area: str, co_prova: int, positions: range | None = None) -> dict[int, dict]:
    """Devolve {posição: dados do item} da prova indicada (só as posições pedidas, se informadas)."""
    out: dict[int, dict] = {}
    for r in _rows(csv_path, area):
        if int(r["CO_PROVA"]) != co_prova:
            continue
        if positions is not None and int(r["CO_POSICAO"]) not in positions:
            continue
        out[int(r["CO_POSICAO"])] = {
            "co_item": int(r["CO_ITEM"]),
            "co_prova": co_prova,
            "habilidade": int(r["CO_HABILIDADE"]) if r["CO_HABILIDADE"].strip() else None,
            "gabarito": r["TX_GABARITO"].strip(),
            "abandonado": r["IN_ITEM_ABAN"].strip() == "1",
            "motivo_abandono": r["TX_MOTIVO_ABAN"].strip() or None,
            "nu_param_a": _float(r["NU_PARAM_A"]),
            "nu_param_b": _float(r["NU_PARAM_B"]),
            "nu_param_c": _float(r["NU_PARAM_C"]),
        }
    return out
