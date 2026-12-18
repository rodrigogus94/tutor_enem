"""Distribuição das alternativas marcadas e taxa de acerto, a partir dos resultados dos microdados do Inep.

Os microdados trazem, por participante presente, a prova realizada (CO_PROVA_MT) e as 45 respostas
(TX_RESPOSTAS_MT: A a E, `*` = dupla marcação, `.` = em branco; Dicionário dos Microdados 2023).
Só os totais por prova e posição são guardados; nenhum dado de participante é gravado.

Definições usadas (iguais em todos os anos):
- participante = TP_PRESENCA_MT == 1 (presente na prova) que fez a prova (CO_PROVA_MT) importada;
- taxa de acerto = acertos ÷ participantes (em branco e dupla marcação contam como erro);
- BRANCO no banco = em branco + dupla marcação (a tabela não distingue os dois).
"""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import struct
import zipfile
from collections import Counter
from typing import Iterable

from tutor import db
from tutor.ingest.remote_zip import open_remote

LETTERS = "ABCDE"
NEWLINE = bytes([10])
EOL = chr(10)
NEEDED = ("TP_PRESENCA_MT", "CO_PROVA_MT", "TX_RESPOSTAS_MT", "TX_GABARITO_MT")


class ResultsError(ValueError):
    pass


def aggregate(lines: Iterable[str], wanted: dict[int, int], n_items: int = 45) -> dict:
    """`lines`: o CSV (separador `;`), cabeçalho incluso. `wanted`: {CO_PROVA: primeira posição}.
    Devolve os totais por prova e posição, e o gabarito visto em cada prova."""
    it = iter(lines)
    header = next(it).strip().lstrip("﻿").split(";")
    try:
        idx = {c: header.index(c) for c in NEEDED}
    except ValueError as e:
        raise ResultsError(f"coluna ausente no CSV: {e}") from None
    top = max(idx.values())
    out: dict[int, dict] = {co: {"presentes": 0, "posicoes": {first + k: Counter() for k in range(n_items)},
                                 "gabaritos": Counter()} for co, first in wanted.items()}
    rows = 0
    for line in it:
        rows += 1
        cells = line.rstrip("\n").split(";", top + 1)
        if len(cells) <= top or cells[idx["TP_PRESENCA_MT"]] != "1":
            continue
        try:
            co = int(cells[idx["CO_PROVA_MT"]])
        except ValueError:
            continue
        agg = out.get(co)
        if agg is None:
            continue
        answers = cells[idx["TX_RESPOSTAS_MT"]].strip()
        if len(answers) < n_items:
            continue                                  # presente sem respostas registradas: não entra
        agg["presentes"] += 1
        agg["gabaritos"][cells[idx["TX_GABARITO_MT"]].strip()[:n_items]] += 1
        for k in range(n_items):
            ch = answers[k]
            agg["posicoes"][wanted[co] + k][ch if ch in LETTERS else "BRANCO"] += 1
    return {"linhas": rows, "provas": {
        str(co): {"presentes": a["presentes"], "gabarito_mais_comum": (a["gabaritos"].most_common(1) or [("", 0)])[0][0],
                  "posicoes": {str(p): dict(c) for p, c in a["posicoes"].items()}}
        for co, a in out.items()}}


def inflate64_lines(rf, info, chunk: int = 8 << 20):
    """Linhas de uma entrada do ZIP comprimida com Deflate64 (método 9, usado no ZIP de 2025), que o
    `zipfile` do Python não lê. Decodifica em fluxo com `inflate64` (extra `ingest`)."""
    import inflate64

    rf.seek(info.header_offset)
    header = rf.read(30)
    name_len, extra_len = struct.unpack("<HH", header[26:30])
    rf.seek(info.header_offset + 30 + name_len + extra_len)
    inflater, remaining, tail = inflate64.Inflater(), info.compress_size, b""
    while remaining > 0:
        block = rf.read(min(chunk, remaining))
        if not block:
            raise ResultsError("o ZIP terminou antes do fim da entrada")
        remaining -= len(block)
        data = tail + inflater.inflate(block)
        *complete, tail = data.split(NEWLINE)
        for line in complete:
            yield line.decode("latin-1") + EOL
    if tail:
        yield tail.decode("latin-1") + EOL


def stream_year(zip_url: str, csv_suffix: str, wanted: dict[int, int], progress=None) -> dict:
    """Lê o CSV de resultados direto do ZIP remoto (HTTP Range), em fluxo, sem gravar o arquivo."""
    rf = open_remote(zip_url, block=8 << 20, max_cache=3)
    with zipfile.ZipFile(rf) as z:
        info = next((i for i in z.infolist() if i.filename.endswith(csv_suffix)), None)
        if info is None:
            raise ResultsError(f"{csv_suffix} não está no ZIP")
        def counted(source):
            for n, line in enumerate(source):
                if progress and n % 250_000 == 0:
                    progress(n, rf.bytes_fetched)
                yield line

        if info.compress_type == 9:                  # Deflate64
            data = aggregate(counted(inflate64_lines(rf, info)), wanted)
        else:
            with z.open(info) as raw:
                data = aggregate(counted(io.TextIOWrapper(raw, encoding="latin-1", newline="")), wanted)
    data.update({"zip_url": zip_url, "arquivo": csv_suffix, "zip_bytes": rf._size, "bytes_baixados": rf.bytes_fetched})
    return data


def checksum(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def import_stats(conn: sqlite3.Connection, year: int, data: dict, accessed_at: str, area: str = "MT") -> dict:
    """Grava item_alt_stats e taxa_acerto_inep das questões do ano. Para se o gabarito do CSV não bater
    com o do banco (sinal de que as posições estão desalinhadas)."""
    from tutor.ingest.exam import LICENSE_UNCONFIRMED
    rows = conn.execute("SELECT id, numero_questao, gabarito, co_prova FROM items WHERE area=? AND ano=? ORDER BY numero_questao",
                        (area, year)).fetchall()
    if not rows:
        raise ResultsError(f"não há questões de {area} em {year}")
    co = str(rows[0]["co_prova"])
    prova = data["provas"].get(co)
    if prova is None or prova["presentes"] == 0:
        raise ResultsError(f"nenhum participante da prova {co} no arquivo de {year}")
    key = prova["gabarito_mais_comum"]
    first = min(int(p) for p in prova["posicoes"])
    bad = [r["numero_questao"] for r in rows
           if key[r["numero_questao"] - first] not in (r["gabarito"], "*", ".", "9")]
    if bad:
        raise ResultsError(f"gabarito do CSV diverge do banco nas questões {bad}: posições desalinhadas")
    src = conn.execute("SELECT id FROM sources WHERE file_hash=?", (checksum(data),)).fetchone()
    source_id = src["id"] if src else db.add_source(conn, {
        "document": f"Microdados do Enem {year}: resultados de Matemática, totais por alternativa da prova {co} "
                    f"({prova['presentes']} participantes presentes; calculado por este projeto)",
        "locator": f"{data.get('zip_url') or f'https://download.inep.gov.br/microdados/microdados_enem_{year}.zip'} "
                   f"({data.get('arquivo', 'CSV de resultados')}, colunas TP_PRESENCA_MT, CO_PROVA_MT, TX_RESPOSTAS_MT)",
        "year": year, "license": LICENSE_UNCONFIRMED, "accessed_at": accessed_at, "file_hash": checksum(data)})
    n = 0
    for r in rows:
        counts = prova["posicoes"][str(r["numero_questao"])]
        total = sum(counts.values())
        conn.execute("DELETE FROM item_alt_stats WHERE item_id=?", (r["id"],))
        for alt in (*LETTERS, "BRANCO"):
            conn.execute("INSERT INTO item_alt_stats (item_id, alternativa, n, source_id) VALUES (?,?,?,?)",
                         (r["id"], alt, int(counts.get(alt, 0)), source_id))
        rate = counts.get(r["gabarito"], 0) / total if total else None
        conn.execute("UPDATE items SET taxa_acerto_inep=? WHERE id=?",
                     (rate if rate is not None and 0 < rate < 1 else None, r["id"]))
        n += 1
    conn.commit()
    return {"ano": year, "co_prova": int(co), "participantes": prova["presentes"], "questoes": n}
