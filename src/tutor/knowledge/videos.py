"""Catálogo de vídeos: só link e minutagem, nunca o arquivo.

Regra do projeto: vídeo curado por pessoa. Quem cura assiste ao trecho, anota os minutos
e assina (`revisado_por`). Por isso a carga recusa catálogo sem revisor e nunca aceita
minutagem presumida. A fonte guardada é o próprio registro do vídeo; o `file_hash` é o
SHA-256 de "url|titulo|canal" (o vídeo não é baixado, então não há arquivo para hashear).
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import yaml

from tutor import db


class VideoCatalogError(ValueError):
    pass


def _check(entry: dict, n: int) -> list[str]:
    errs = []
    for f in ("titulo", "url", "canal", "licenca", "acessado_em"):
        if not isinstance(entry.get(f), (str, date)) or (isinstance(entry.get(f), str) and not entry[f].strip()):
            errs.append(f"vídeo {n}: campo obrigatório ausente ou vazio: {f}")
    url = entry.get("url")
    if isinstance(url, str) and (urlparse(url).scheme != "https" or not urlparse(url).netloc):
        errs.append(f"vídeo {n}: a URL deve ser https")
    a, b = entry.get("inicio_s"), entry.get("fim_s")
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (a, b)):
        errs.append(f"vídeo {n}: inicio_s e fim_s devem ser inteiros (segundos), vistos por quem cura")
    elif not 0 <= a < b:
        errs.append(f"vídeo {n}: é preciso 0 <= inicio_s < fim_s")
    if not entry.get("habilidades"):
        errs.append(f"vídeo {n}: informe ao menos uma habilidade")
    return errs


def load_videos(conn: sqlite3.Connection, data: dict, area: str) -> int:
    """Carrega o catálogo (atômico). Devolve quantas linhas de `videos` foram gravadas."""
    reviewer = (data or {}).get("revisado_por")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise VideoCatalogError("informe quem assistiu e revisou os trechos (revisado_por)")
    entries = (data or {}).get("videos") or []
    ids = {r["codigo"]: r["id"] for r in conn.execute("SELECT id, codigo FROM skills WHERE area=?", (area,))}
    errors: list[str] = []
    for n, e in enumerate(entries, 1):
        errors += _check(e, n)
        for h in e.get("habilidades") or []:
            if h not in ids:
                errors.append(f"vídeo {n}: habilidade desconhecida na área {area}: {h}")
    if errors:
        raise VideoCatalogError("; ".join(errors))

    rows = 0
    try:
        conn.execute("DELETE FROM videos WHERE skill_id IN (SELECT id FROM skills WHERE area=?)", (area,))
        for e in entries:
            accessed = e["acessado_em"] if isinstance(e["acessado_em"], str) else e["acessado_em"].isoformat()
            digest = hashlib.sha256(f"{e['url']}|{e['titulo']}|{e['canal']}".encode()).hexdigest()
            src = conn.execute(
                "SELECT id FROM sources WHERE file_hash=? AND locator=?", (digest, e["url"])).fetchone()
            src_id = src["id"] if src else db.add_source(conn, {
                "document": f"Vídeo: {e['titulo']} ({e['canal']}); trecho revisado por {reviewer}",
                "locator": e["url"], "year": int(e.get("ano") or accessed[:4]),
                "license": e["licenca"], "accessed_at": accessed, "file_hash": digest})
            for h in e["habilidades"]:
                db.add_video(conn, titulo=e["titulo"], url=e["url"], inicio_s=e["inicio_s"],
                             fim_s=e["fim_s"], skill_id=ids[h], source_id=src_id)
                rows += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return rows


def load_videos_file(conn: sqlite3.Connection, path: str | Path, area: str) -> int:
    return load_videos(conn, yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}, area)


def video_link(url: str, start_s: int) -> str:
    """Link com o minuto inicial (YouTube aceita ?t=segundos; outros hosts ignoram)."""
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}t={start_s}" if "youtube.com" in url or "youtu.be" in url else url
