"""Protótipo: questões do Inep como texto (sem OCR), lado a lado com a imagem original. Uso LOCAL.

    python scripts/proto_questoes_texto.py                      # estatística das 270 questões + página com as amostras
    python scripts/proto_questoes_texto.py --questoes 2020:138,2021:150
    python scripts/proto_questoes_texto.py --todas             # página com todas as questões (para revisão)

Saída em data/proto/ (fora do Git: contém texto e figuras de provas do Inep, ver D26).
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pymupdf  # noqa: E402

from tutor.ingest import pdf_inep, pdf_text  # noqa: E402

AMOSTRA = ["2020:138", "2020:139", "2020:142", "2020:136", "2021:150", "2022:160", "2023:145", "2024:170", "2025:175", "2025:140"]
CSS = """
body{font:16px/1.5 system-ui,Segoe UI,sans-serif;margin:0;background:#f4f5f7;color:#122033}
h1{margin:1rem} .q{margin:1rem;background:#fff;border:1px solid #d5d9e0;border-radius:10px;overflow:hidden}
.q h2{margin:0;padding:.5rem 1rem;background:#e7eef7;font-size:1rem}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:0}.cols>div{padding:1rem;min-width:0}
.cols>div+div{border-inline-start:1px solid #d5d9e0}
.cols h3{margin:0 0 .5rem;font-size:.8rem;text-transform:uppercase;color:#4a5b6e}
img{max-width:100%;height:auto} img.formula{height:1.4em;vertical-align:middle} p.formula-bloco{margin:.5rem 0}
.alts{list-style:none;padding:0;margin:.75rem 0 0}.alts li{display:flex;gap:.75rem;padding:.25rem 0}
.alts b{flex:0 0 1.5rem}.aviso{background:#fff3cd;border:1px solid #e0c36a;padding:.4rem .6rem;border-radius:6px;font-size:.85rem}
p{margin:.4rem 0}
"""


def blocos_html(blocos: list[dict], pasta: str) -> str:
    out = []
    for b in blocos:
        if b["tipo"] == "texto":
            out.append(f"<p>{b['html']}</p>")
        else:
            largura = f' style="width:{b["largura_pt"] * 1.333:.0f}px"' if b.get("largura_pt") else ""
            cls = "formula-bloco" if b.get("formula") else "figura"
            out.append(f'<p class="{cls}"><img src="{pasta}/{b["arquivo"]}" alt="{"equação" if b.get("formula") else "figura"}"{largura}></p>')
    return "".join(out)


def questao_html(ano: int, n: int, q: dict, imagem_rel: str) -> str:
    enun = blocos_html(q["enunciado"], "figuras").replace('src="figuras/', f'src="figuras/')
    alts = ""
    if q["alternativas"]:
        alts = '<ul class="alts">' + "".join(
            f'<li><b>{l}</b><div>{blocos_html(q["alternativas"][l], "figuras")}</div></li>' for l in "ABCDE" if l in q["alternativas"]
        ) + "</ul>"
    if q.get("alternativas_imagem"):
        im = q["alternativas_imagem"]
        alts = f'<p class="figura"><img src="figuras/{im["arquivo"]}" alt="alternativas A a E" style="width:{im["largura_pt"] * 1.333:.0f}px"></p>'
    aviso = "" if q["alternativas_ok"] else '<p class="aviso">Alternativas não separadas: nesta questão a tela deve usar a imagem completa.</p>'
    return (f'<section class="q" id="q{ano}-{n}"><h2>Enem {ano}, questão {n}</h2><div class="cols">'
            f'<div><h3>Imagem original (como é hoje)</h3><img src="{imagem_rel}" alt="questão {n}"></div>'
            f'<div><h3>Texto reconstruído</h3>{aviso}{enun}{alts}</div></div></section>')


def riscos(q: dict) -> list[str]:
    """Sinais de que a reconstrução em texto pode não estar fiel (a questão deve ser revisada ou cair na imagem)."""
    import re
    out = []
    if not q["alternativas_ok"]:
        out.append("alternativas não separadas")
    sem_tag = lambda t: re.sub(r"<[^>]+>", "", t).strip()   # noqa: E731
    enun = [sem_tag(b["html"]) for b in q["enunciado"] if b["tipo"] == "texto"]
    alts = [sem_tag(b["html"]) for bl in q["alternativas"].values() for b in bl if b["tipo"] == "texto"]
    if q.get("recorte_cortado"):
        out.append("recorte de fórmula possivelmente cortado")
    if not any(enun):
        out.append("sem texto no enunciado")
    # no enunciado, uma "frase" só de números/R$ costuma ser rótulo de eixo que escapou da figura
    if any(re.fullmatch(r"[\s\d−\-.,%R$]+", t) for t in enun if t):
        out.append("rótulo solto (número ou R$ perdido)")
    if any(0 < len(t) <= 2 for t in enun):
        out.append("fragmento de 1 ou 2 caracteres")
    if any("�" in t for t in enun + alts):
        out.append("caractere inválido")
    return out


def processar(anos_q: dict[int, list[int]], out: Path) -> tuple[dict, list[str]]:
    fig = out / "figuras"
    resultados: dict[str, dict] = {}
    secoes: list[str] = []
    for ano, nums in anos_q.items():
        doc = pymupdf.open(str(ROOT / "data" / "raw" / f"{ano}_PV_impresso_D2_CD5.pdf"))
        segs, _ = pdf_inep.question_segments(doc, 136, 180)
        for n in nums:
            if n not in segs:
                continue
            q = pdf_text.extrair_questao(doc, segs[n], fig, f"{ano}_{n}")
            resultados[f"{ano}:{n}"] = q
            secoes.append(questao_html(ano, n, q, f"../images/{ano}_MT_{n}.png"))
    return resultados, secoes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questoes", default=",".join(AMOSTRA))
    ap.add_argument("--todas", action="store_true")
    ap.add_argument("--saida", default="questoes-texto.html", help="nome do arquivo HTML em data/proto/")
    args = ap.parse_args()
    out = ROOT / "data" / "proto"
    out.mkdir(parents=True, exist_ok=True)

    # estatística das 270 questões
    todos = {a: list(range(136, 181)) for a in range(2020, 2026)}
    res, secoes_todas = processar(todos, out)
    n = len(res)
    ok = sum(1 for q in res.values() if q["alternativas_ok"])
    com_texto = sum(1 for q in res.values() if any(b["tipo"] == "texto" and b["html"] for b in q["enunciado"]))
    sup = sum(1 for q in res.values() if "<sup>" in json.dumps(q, ensure_ascii=False))
    sub = sum(1 for q in res.values() if "<sub>" in json.dumps(q, ensure_ascii=False))
    figs = sum(1 for q in res.values() if any(b["tipo"] == "figura" for b in q["enunciado"]))
    inline = sum(1 for q in res.values() if 'class=\\"formula\\"' in json.dumps(q, ensure_ascii=False))
    print(f"questões lidas: {n}")
    print(f"  com enunciado em texto: {com_texto}")
    print(f"  alternativas separadas (A a E, cada uma com texto ou figura): {ok} ({100 * ok / n:.0f}%)")
    print(f"  com expoente reconstruído: {sup} | com índice: {sub}")
    print(f"  com figura no enunciado: {figs} | com fórmula em imagem na linha: {inline}")
    marcadas = {k: riscos(v) for k, v in res.items()}
    limpas = [k for k, r in marcadas.items() if not r]
    print(f"  SEM nenhum sinal de risco: {len(limpas)} ({100 * len(limpas) / n:.0f}%) | com algum sinal: {n - len(limpas)}")
    for motivo in ["recorte de fórmula possivelmente cortado", "alternativas não separadas", "sem texto no enunciado", "rótulo solto (número ou R$ perdido)", "fragmento de 1 ou 2 caracteres", "caractere inválido"]:
        print(f"     {motivo}: {sum(1 for r in marcadas.values() if motivo in r)}")
    (out / "riscos.json").write_text(json.dumps(marcadas, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "estatistica.json").write_text(json.dumps({k: {"alternativas_ok": v["alternativas_ok"]} for k, v in res.items()}, indent=1), encoding="utf-8")

    if args.todas:
        secoes = secoes_todas
    else:
        escolhidas = [tuple(map(int, x.split(":"))) for x in args.questoes.split(",") if x]
        mapa = {f"{a}:{n}": s for (a, n), s in zip([(k.split(":")[0], k.split(":")[1]) for k in res], secoes_todas)}
        secoes = [mapa[f"{a}:{n}"] for a, n in escolhidas if f"{a}:{n}" in mapa]
    pagina = (f'<!doctype html><meta charset="utf-8"><title>Protótipo: questões como texto</title><style>{CSS}</style>'
              f"<h1>Protótipo: questões como texto ({len(secoes)} questões)</h1>" + "".join(secoes))
    (out / args.saida).write_text(pagina, encoding="utf-8")
    print("página:", out / args.saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
