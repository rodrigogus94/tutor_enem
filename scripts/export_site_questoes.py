"""Gera as questões do site (D47): site/database/questoes.json e as imagens em site/public/assets/questoes/.

Uso:  python scripts/export_site_questoes.py [--db data/db/tutor.db] [--images data/images]
Depois, para carregar no banco do site:  php site/database/carregar-questoes.php  (o Docker faz isso sozinho ao subir)

O arquivo guarda só o necessário para praticar: id, área, ano, número, gabarito, habilidade, nome da imagem e o link da prova no Inep.
As imagens viram WebP sem perda (cerca de 40% do tamanho do PNG) quando o Pillow está instalado (extra `ingest`); sem ele, são copiadas como PNG.
Nada disto vai para o Git (licença das provas em confirmação, ver D27): .gitignore já exclui as duas saídas.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LETTERS = "ABCDE"


def exam_links(conn: sqlite3.Connection) -> dict[int, str | None]:
    """Endereço da prova impressa de cada ano no site do Inep (a fonte registrada na importação)."""
    out: dict[int, str | None] = {}
    for (year,) in conn.execute("SELECT DISTINCT ano FROM items"):
        row = conn.execute("SELECT locator FROM sources WHERE document LIKE ? AND locator LIKE 'https://%' LIMIT 1",
                           (f"Enem {year}, prova impressa%",)).fetchone()
        out[year] = row[0] if row else None
    return out


def build(conn: sqlite3.Connection, images_dir: Path, webp: bool) -> tuple[dict, list[tuple[Path, str]]]:
    """Devolve o conteúdo do JSON e a lista (arquivo de origem, nome de saída) das imagens a gerar. Para se algo estiver errado."""
    conn.row_factory = sqlite3.Row
    links = exam_links(conn)
    skills = {}
    for r in conn.execute("SELECT area, codigo, competencia, descricao FROM skills ORDER BY id"):
        skills[f"{r['area']}-{r['codigo']}"] = {"chave": f"{r['area']}-{r['codigo']}", "area": r["area"], "codigo": r["codigo"],
                                                 "competencia": r["competencia"], "descricao": " ".join(r["descricao"].split())}
    questions, images, problems = [], [], []
    rows = conn.execute("SELECT i.id, i.area, i.ano, i.numero_questao, i.gabarito, i.imagem_path, s.area AS sarea, s.codigo AS scod"
                        " FROM items i JOIN skills s ON s.id = i.skill_id ORDER BY i.id").fetchall()
    for r in rows:
        src = images_dir / Path(r["imagem_path"] or "").name
        name = src.stem + (".webp" if webp else ".png")
        if r["gabarito"] not in LETTERS:
            problems.append(f"questão {r['id']}: gabarito inválido {r['gabarito']!r}")
        if not src.is_file():
            problems.append(f"questão {r['id']}: imagem não encontrada ({src})")
        questions.append({"id": r["id"], "area": r["area"], "ano": r["ano"], "numero": r["numero_questao"], "gabarito": r["gabarito"],
                          "habilidade": f"{r['sarea']}-{r['scod']}", "imagem": name, "link_prova": links.get(r["ano"])})
        images.append((src, name))
    if problems:
        raise SystemExit("\n".join(problems[:20]) + (f"\n... e mais {len(problems) - 20}" if len(problems) > 20 else ""))
    used = {q["habilidade"] for q in questions}
    return {"versao": 1, "habilidades": [skills[k] for k in skills if k in used], "questoes": questions}, images


def write_images(images: list[tuple[Path, str]], out_dir: Path, webp: bool) -> tuple[int, int]:
    """Converte ou copia só o que mudou. Devolve (gravadas, total)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for src, name in images:
        dst = out_dir / name
        if dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
            continue
        if webp:
            from PIL import Image
            with Image.open(src) as im:
                im.convert("RGB").save(dst, "WEBP", lossless=True, method=6)
        else:
            dst.write_bytes(src.read_bytes())
        done += 1
    return done, len(images)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(ROOT / "data" / "db" / "tutor.db"))
    ap.add_argument("--images", default=str(ROOT / "data" / "images"))
    ap.add_argument("--out-json", default=str(ROOT / "site" / "database" / "questoes.json"))
    ap.add_argument("--out-images", default=str(ROOT / "site" / "public" / "assets" / "questoes"))
    ap.add_argument("--png", action="store_true", help="não converte para WebP (copia o PNG)")
    args = ap.parse_args()
    if not Path(args.db).is_file():
        raise SystemExit(f"banco não encontrado: {args.db}. Monte-o antes (README, 'Montar o banco local').")
    try:
        import PIL  # noqa: F401
        webp = not args.png
    except ImportError:
        webp = False
        print("aviso: Pillow não está instalado; as imagens serão copiadas como PNG (maiores). `pip install \"pillow==13.0.0\"` para WebP.")
    conn = sqlite3.connect(args.db)
    data, images = build(conn, Path(args.images), webp)
    done, total = write_images(images, Path(args.out_images), webp)
    Path(args.out_json).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    size = sum(f.stat().st_size for f in Path(args.out_images).glob("*")) / 1e6
    print(f"escrito: {args.out_json} ({len(data['questoes'])} questões, {len(data['habilidades'])} habilidades)")
    print(f"imagens: {done} gravadas agora, {total} no total, {size:.0f} MB em {args.out_images}")


if __name__ == "__main__":
    main()
