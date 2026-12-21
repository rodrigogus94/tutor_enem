"""Distribuição das alternativas marcadas e taxa de acerto, a partir dos resultados dos microdados do Inep.

Os microdados trazem, por participante presente, a prova realizada (CO_PROVA_MT) e as 45 respostas
(TX_RESPOSTAS_MT: A a E, `*` = dupla marcação, `.` = em branco; Dicionário dos Microdados 2023).
Só os totais por prova e posição são guardados; nenhum dado de participante é gravado.

Definições usadas (iguais em todos os anos e áreas):
- participante = TP_PRESENCA_<área> == 1 (presente na prova) que fez a prova (CO_PROVA_<área>) importada;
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
AREA_NOME = {"MT": "Matemática", "CN": "Ciências da Natureza", "CH": "Ciências Humanas", "LC": "Linguagens e Códigos"}
# Onde ficam as questões importadas dentro das linhas de respostas e de gabarito dos microdados (Dicionário dos Microdados, notas 4 a 7):
#  - MT, CN e CH: 45 posições, na ordem da prova;
#  - LC: as respostas têm 45 posições e as 5 primeiras são da língua estrangeira (inglês ou espanhol), então as questões 6 a 45
#    ficam nas posições 5 a 44; o gabarito tem 50 posições (5 de inglês + 5 de espanhol + 40 comuns), então elas ficam nas posições 10 a 49.
# O gabarito do CSV é conferido contra o do banco em import_stats: se este deslocamento estiver errado, a importação para com erro.
AREA_LAYOUT = {"MT": {"n": 45, "resp": 0, "gab": 0}, "CN": {"n": 45, "resp": 0, "gab": 0},
               "CH": {"n": 45, "resp": 0, "gab": 0}, "LC": {"n": 40, "resp": 5, "gab": 10}}


class ResultsError(ValueError):
    pass


def aggregate_areas(lines: Iterable[str], spec: dict[str, dict[int, int]], layouts: dict | None = None) -> dict:
    """Uma única passada pelo CSV para várias áreas. `spec`: {sigla da área: {CO_PROVA: primeira posição}}.
    Devolve {"linhas": n, "areas": {sigla: {"provas": {CO_PROVA: {presentes, gabarito_mais_comum, posicoes}}}}}.
    As posições são numeradas pelo número da questão na prova (ex.: Matemática 136 a 180)."""
    layouts = layouts or AREA_LAYOUT
    it = iter(lines)
    header = next(it).strip().lstrip("\ufeff").split(";")
    cols: dict[str, dict[str, int]] = {}
    try:
        for area in spec:
            cols[area] = {k: header.index(f"{k}_{area}") for k in ("TP_PRESENCA", "CO_PROVA", "TX_RESPOSTAS", "TX_GABARITO")}
    except ValueError as e:
        raise ResultsError(f"coluna ausente no CSV: {e}") from None
    top = max(i for c in cols.values() for i in c.values())
    out: dict[str, dict[int, dict]] = {}
    for area, wanted in spec.items():
        n_items = layouts[area]["n"]
        out[area] = {co: {"presentes": 0, "posicoes": {first + k: Counter() for k in range(n_items)}, "gabaritos": Counter()}
                     for co, first in wanted.items()}
    rows = 0
    for line in it:
        rows += 1
        cells = line.rstrip("\n").split(";", top + 1)
        if len(cells) <= top:
            continue
        for area, wanted in spec.items():
            c = cols[area]
            if cells[c["TP_PRESENCA"]] != "1":
                continue
            try:
                co = int(cells[c["CO_PROVA"]])
            except ValueError:
                continue
            agg = out[area].get(co)
            if agg is None:
                continue
            lay = layouts[area]
            answers = cells[c["TX_RESPOSTAS"]].strip()
            if len(answers) < lay["resp"] + lay["n"]:
                continue                              # presente sem respostas registradas: não entra
            agg["presentes"] += 1
            key = cells[c["TX_GABARITO"]].strip()
            agg["gabaritos"][key[lay["gab"]:lay["gab"] + lay["n"]]] += 1
            first = wanted[co]
            for k in range(lay["n"]):
                ch = answers[lay["resp"] + k]
                agg["posicoes"][first + k][ch if ch in LETTERS else "BRANCO"] += 1
    return {"linhas": rows, "areas": {
        area: {"provas": {
            str(co): {"presentes": a["presentes"], "gabarito_mais_comum": (a["gabaritos"].most_common(1) or [("", 0)])[0][0],
                      "posicoes": {str(p): dict(c) for p, c in a["posicoes"].items()}}
            for co, a in provas.items()}}
        for area, provas in out.items()}}


def aggregate(lines: Iterable[str], wanted: dict[int, int], n_items: int = 45) -> dict:
    """Só Matemática (forma original, que continua valendo). `lines`: o CSV (separador `;`), cabeçalho incluso.
    `wanted`: {CO_PROVA: primeira posição}. Devolve os totais por prova e posição, e o gabarito visto em cada prova."""
    res = aggregate_areas(lines, {"MT": wanted}, {"MT": {"n": n_items, "resp": 0, "gab": 0}})
    return {"linhas": res["linhas"], "provas": res["areas"]["MT"]["provas"]}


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


def stream_year(zip_url: str, csv_suffix: str, wanted: dict[int, int] | None, progress=None,
                spec: dict[str, dict[int, int]] | None = None) -> dict:
    """Lê o CSV de resultados direto do ZIP remoto (HTTP Range), em fluxo, sem gravar o arquivo.
    Com `spec` ({área: {CO_PROVA: primeira posição}}) lê várias áreas de uma vez; sem ele, só Matemática (`wanted`)."""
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

        def agg(lines):
            return aggregate_areas(lines, spec) if spec else aggregate(lines, wanted)

        if info.compress_type == 9:                  # Deflate64
            data = agg(counted(inflate64_lines(rf, info)))
        else:
            with z.open(info) as raw:
                data = agg(counted(io.TextIOWrapper(raw, encoding="latin-1", newline="")))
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
        "document": f"Microdados do Enem {year}: resultados de {AREA_NOME[area]}, totais por alternativa da prova {co} "
                    f"({prova['presentes']} participantes presentes; calculado por este projeto)",
        "locator": f"{data.get('zip_url') or f'https://download.inep.gov.br/microdados/microdados_enem_{year}.zip'} "
                   f"({data.get('arquivo', 'CSV de resultados')}, colunas TP_PRESENCA_{area}, CO_PROVA_{area}, TX_RESPOSTAS_{area})",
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
