"""Baixa do Inep, para data/raw/ (fora do Git), os arquivos pequenos de um ano.

Uso:  python scripts/fetch_inep.py --year 2023

O que baixa (só estes, sem os microdados de 1,7 GB):
  - da página de provas e gabaritos: caderno e gabarito do Dia 2 (caderno informado);
  - de dentro do ZIP dos microdados, por leitura parcial (HTTP Range): a tabela de
    itens (ITENS_PROVA), o Leia-me e o dicionário de dados.
Cada arquivo baixado tem o hash sha256 impresso, para registrar em FONTES.md.
Requer internet. O app em si nunca usa este script.
"""
from __future__ import annotations

import argparse
import hashlib
import urllib.request
import zipfile
from pathlib import Path

from tutor.ingest.remote_zip import USER_AGENT, open_remote

ROOT = Path(__file__).resolve().parent.parent
PROVAS = "https://download.inep.gov.br/enem/provas_e_gabaritos"
MICRODADOS = "https://download.inep.gov.br/microdados/microdados_enem_{year}.zip"
WANTED = ("ITENS_PROVA_", "Leia_Me", "Dicionário_Microdados")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"já existe, não baixado de novo: {dest.name}")
        return
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as r:
        dest.write_bytes(r.read())
    print(f"baixado: {dest.name}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", type=int, default=2023)
    ap.add_argument("--caderno", default="CD5", help="caderno do Dia 2 (padrão CD5)")
    ap.add_argument("--dia1-caderno", default=None, help="também baixa o caderno e o gabarito do Dia 1 (Linguagens e Humanas), por exemplo CD1")
    args = ap.parse_args()
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    names = [f"{args.year}_{kind}_impresso_D2_{args.caderno}.pdf" for kind in ("PV", "GB")]
    if args.dia1_caderno:
        names += [f"{args.year}_{kind}_impresso_D1_{args.dia1_caderno}.pdf" for kind in ("PV", "GB")]
    for name in names:
        download(f"{PROVAS}/{name}", raw / name)

    out = raw / f"microdados_{args.year}"
    out.mkdir(exist_ok=True)
    rf = open_remote(MICRODADOS.format(year=args.year))
    with zipfile.ZipFile(rf) as z:
        for info in z.infolist():
            base = Path(info.filename).name
            if base.startswith(WANTED) and base.lower().endswith((".csv", ".pdf", ".xlsx")):
                dest = out / base
                if not dest.exists():
                    dest.write_bytes(z.read(info))
                    print(f"extraído do ZIP: {base}")
    print(f"(bytes baixados do ZIP: {rf.bytes_fetched:,})")

    print("\nHashes sha256:")
    for p in sorted(list(raw.glob(f"{args.year}_*.pdf")) + list(out.glob("*"))):
        print(f"  {sha256(p)}  {p.relative_to(raw)}")


if __name__ == "__main__":
    main()
