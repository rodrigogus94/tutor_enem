"""Gera site/app/pratica_assuntos.json a partir de config/pratica_assuntos.yaml (prática de questões por assunto, D46).

Uso:  python scripts/export_pratica_assuntos.py [--db data/db/tutor.db]
Recusa gerar se alguma habilidade não existir no banco do app ou não tiver questão (quando o banco está disponível).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
KEY = re.compile(r"^(MT|LC|CN|CH)-H(?:[1-9]|[12]\d|30)$")


def build(src: Path) -> dict[str, list[str]]:
    data = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
    out: dict[str, list[str]] = {}
    for topic, keys in (data.get("assuntos") or {}).items():
        if not re.fullmatch(r"[a-z]+/[a-z0-9-]+", topic):
            raise SystemExit(f"assunto inválido: {topic}")
        if not keys or any(not KEY.match(str(k)) for k in keys) or len(set(keys)) != len(keys):
            raise SystemExit(f"habilidades inválidas em {topic}: {keys}")
        out[topic] = [str(k) for k in keys]
    return out


def check_against_db(mapping: dict[str, list[str]], db_path: Path) -> list[str]:
    conn = sqlite3.connect(db_path)
    have = {f"{a}-{c}": n for a, c, n in conn.execute(
        "SELECT s.area, s.codigo, COUNT(i.id) FROM skills s LEFT JOIN items i ON i.skill_id = s.id GROUP BY s.id")}
    problems = []
    for topic, keys in mapping.items():
        for k in keys:
            if k not in have:
                problems.append(f"{topic}: {k} não existe no banco do app")
            elif have[k] == 0:
                problems.append(f"{topic}: {k} não tem questões")
        if sum(have.get(k, 0) for k in keys) == 0:
            problems.append(f"{topic}: nenhuma questão no banco")
    return problems


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default=str(ROOT / "config" / "pratica_assuntos.yaml"))
    ap.add_argument("--db", default=str(ROOT / "data" / "db" / "tutor.db"))
    ap.add_argument("--out", default=str(ROOT / "site" / "app" / "pratica_assuntos.json"))
    args = ap.parse_args()
    mapping = build(Path(args.src))
    if Path(args.db).is_file():
        problems = check_against_db(mapping, Path(args.db))
        if problems:
            raise SystemExit("\n".join(problems))
    else:
        print("aviso: banco do app não encontrado; as habilidades não foram conferidas com ele")
    Path(args.out).write_text(json.dumps(mapping, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"escrito: {args.out} ({len(mapping)} assuntos)")


if __name__ == "__main__":
    main()
