"""Pré-requisitos entre habilidades.

Regra do projeto: o grafo é definido e revisado à mão pelo Rodrigo, nunca gerado
por modelo. Por isso o carregamento exige o nome de quem revisou e rejeita
códigos desconhecidos e ciclos. A carga é atômica: se algo falhar, nada é salvo.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml


class PrereqError(ValueError):
    pass


def _find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    state: dict[str, int] = {}  # 1 = visitando, 2 = concluído
    path: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        path.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if state.get(nxt) is None:
                found = visit(nxt)
                if found:
                    return found
        path.pop()
        state[node] = 2
        return None

    for n in list(graph):
        if state.get(n) is None:
            found = visit(n)
            if found:
                return found
    return None


def load_prereqs(
    conn: sqlite3.Connection, mapping: dict[str, list[str]], area: str, reviewer: str
) -> int:
    """Substitui os pré-requisitos da área. `mapping`: {habilidade: [pré-requisitos]}."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise PrereqError("informe quem revisou os pré-requisitos (revisado_por)")
    ids = {
        r["codigo"]: r["id"]
        for r in conn.execute("SELECT id, codigo FROM skills WHERE area=?", (area,))
    }
    graph: dict[str, list[str]] = {}
    for code, pres in (mapping or {}).items():
        pres = list(pres or [])
        for c in [code, *pres]:
            if c not in ids:
                raise PrereqError(f"habilidade desconhecida na área {area}: {c}")
        if code in pres:
            raise PrereqError(f"{code} não pode ser pré-requisito de si mesma")
        graph[code] = pres
    cycle = _find_cycle(graph)
    if cycle:
        raise PrereqError("ciclo nos pré-requisitos: " + " -> ".join(cycle))

    with conn:  # transação: tudo ou nada
        conn.execute(
            "DELETE FROM skill_prereqs WHERE skill_id IN (SELECT id FROM skills WHERE area=?)",
            (area,),
        )
        n = 0
        for code, pres in graph.items():
            for pre in pres:
                conn.execute(
                    "INSERT OR IGNORE INTO skill_prereqs (skill_id, prereq_id, revisado_por)"
                    " VALUES (?,?,?)",
                    (ids[code], ids[pre], reviewer.strip()),
                )
                n += 1
    return n


def load_prereqs_file(conn: sqlite3.Connection, path: str | Path, area: str) -> int:
    """Lê `config/prerequisitos_*.yaml` (campos `revisado_por` e `prerequisitos`)."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return load_prereqs(
        conn, data.get("prerequisitos") or {}, area, reviewer=data.get("revisado_por") or ""
    )
