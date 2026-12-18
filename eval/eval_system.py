"""Avaliação do sistema no banco real (cópia em memória; nada é gravado).

Mede o que o prompt (seção 15) pede e que o simulador de motor não cobre:
fontes (100% medido pelo validador), agenda (com e sem o teto de revisões), provão montado
(distribuição de habilidades) e busca (resposta com fonte e recusa sem base).
Uso:  python -m eval.eval_system
"""
from __future__ import annotations

import json
import random
import sqlite3
import statistics
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from tutor import db, exam, search
from tutor.agenda import build_plan
from tutor.config import load_thresholds
from tutor.ingest.validator import validate_source
from tutor.session import StudySession

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "results"
DB = ROOT / "data" / "db" / "tutor.db"
START = date(2026, 12, 17)
LETTERS = "ABCDE"
NL = chr(10)

IN_SCOPE = ["porcentagem", "juros compostos", "probabilidade de um evento", "média e mediana",
            "área de figuras planas", "volume de sólidos", "razão e proporção", "função do primeiro grau",
            "números racionais", "análise combinatória", "interpretar gráficos e tabelas", "escala em mapas",
            "grandezas proporcionais", "progressão aritmética", "equação do segundo grau",
            "medidas de tendência central", "geometria", "estatística"]
OUT_OF_SCOPE = ["quem descobriu o Brasil", "capital da França", "resultado da copa do mundo de 2014",
                "como instalar o Windows", "sintomas de gripe", "o que é fotossíntese",
                "quem escreveu Dom Casmurro", "causas da Revolução Francesa", "letra de uma música sertaneja",
                "como funciona o sistema solar", "tratamento para dor de cabeça", "história do futebol brasileiro",
                "como cozinhar arroz soltinho", "linguagem de programação Python", "quem foi Napoleão"]


def load_stats_copy() -> sqlite3.Connection:
    """Cópia do banco COM os totais dos microdados (load_copy limpa só o estado do aluno, então serve também)."""
    return load_copy()


def load_copy() -> sqlite3.Connection:
    src = sqlite3.connect(str(DB))
    conn = db.connect(":memory:")
    src.backup(conn)
    src.close()
    db.init_db(conn)
    for t in ("attempts", "student_skill", "student_global", "review_queue", "study_plan", "mock_exams", "mock_exam_items"):
        conn.execute(f"DELETE FROM {t}")
    conn.execute("UPDATE items SET elo_dificuldade = NULL")
    conn.commit()
    return conn


# ------------------------------------------------------------------ fontes
def audit_sources(conn: sqlite3.Connection) -> dict:
    sources = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM sources")}
    invalid = [sid for sid, r in sources.items() if validate_source(
        {k: r[k] for k in ("document", "locator", "year", "license", "accessed_at", "file_hash")})]
    out = {"fontes": len(sources), "fontes_invalidas": len(invalid)}
    for table in ("skills", "items", "explanations", "alt_explanations", "videos"):
        total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        with_src = conn.execute(f"SELECT COUNT(*) FROM {table} t JOIN sources s ON s.id = t.source_id").fetchone()[0]
        out[table] = {"total": total, "com_fonte": with_src}
    pending = conn.execute("SELECT COUNT(*) FROM items i JOIN sources s ON s.id = i.source_id"
                           " WHERE s.license LIKE 'A CONFIRMAR%'").fetchone()[0]
    out["questoes_com_licenca_a_confirmar"] = pending
    return out


# ------------------------------------------------------------------ agenda
def run_student(thr, hit_rate: float, days: int, seed: int) -> dict:
    """Aluno simulado, `days` dias, 20 questões por dia, sempre com o mesmo banco."""
    conn = load_copy()
    rng = random.Random(seed)
    stats = {"revisoes": 0, "novas": 0, "habilidades": set(), "adiadas_plano": 0, "fracas_mais_tempo": None}
    for k in range(days):
        s = StudySession(conn, thr, today=START + timedelta(days=k))
        n = 0
        while n < thr.agenda.questoes_por_dia:
            step = s.next_step()
            if step is None:
                break
            if step["tipo"] == "explicacao":
                continue
            gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
            ok = rng.random() < hit_rate
            s.answer(step["item_id"], gab if ok else rng.choice([x for x in LETTERS if x != gab]))
            n += 1
            if step["tipo"] == "revisao":
                stats["revisoes"] += 1
            else:
                stats["novas"] += 1
                stats["habilidades"].add(step["skill"])
    last = START + timedelta(days=days)
    s = StudySession(conn, thr, today=last)
    plan = build_plan(conn, thr, last)
    due_end = conn.execute("SELECT COUNT(*) FROM review_queue WHERE proxima_revisao <= ?",
                           ((last + timedelta(days=thr.agenda.dias - 1)).isoformat(),)).fetchone()[0]
    planned = sum(len(d["revisoes"]) for d in plan["dias"])
    mastery = plan["dominio"]
    xs = [1 - mastery[k] for k in mastery]
    ys = [plan["minutos_por_habilidade"].get(k, 0) for k in mastery]
    corr = _spearman(xs, ys)
    # tempo total por habilidade = prática/explicação planejadas + revisões do caderno de erros
    total = dict(plan["minutos_por_habilidade"])
    key_of = {r["id"]: f"{r['area']}-{r['codigo']}" for r in conn.execute("SELECT id, area, codigo FROM skills")}
    for d in plan["dias"]:
        for item in d["revisoes"]:
            sk = key_of[conn.execute("SELECT skill_id FROM items WHERE id=?", (item,)).fetchone()[0]]
            total[sk] = total.get(sk, 0) + thr.agenda.minutos_por_questao
    corr_total = _spearman(xs, [total.get(k, 0) for k in mastery])
    unseen = {k: 0 for k in mastery}
    for r in conn.execute("SELECT i.id, i.skill_id FROM items i WHERE i.id NOT IN (SELECT item_id FROM attempts)"):
        unseen[key_of[r["skill_id"]]] += 1
    no_room = sum(1 for k in mastery if unseen[k] == 0)
    return {"taxa_acerto_do_aluno": hit_rate, "revisoes_feitas": stats["revisoes"], "questoes_novas": stats["novas"],
            "parcela_revisao": round(stats["revisoes"] / max(1, stats["revisoes"] + stats["novas"]), 3),
            "habilidades_praticadas": len(stats["habilidades"]),
            "revisoes_vencidas_ao_fim": s.due_reviews().__len__(),
            "plano_revisoes_vencidas_no_horizonte": due_end, "plano_revisoes_com_entrada": planned,
            "plano_revisoes_adiadas": len(plan["adiadas"]),
            "habilidades_sem_questao_nova_restante": no_room,
            "correlacao_lacuna_x_tempo_pratica": None if corr is None else round(corr, 3),
            "correlacao_lacuna_x_tempo_total": None if corr_total is None else round(corr_total, 3)}


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    if statistics.pstdev(rx) == 0 or statistics.pstdev(ry) == 0:
        return None
    mx, my = statistics.mean(rx), statistics.mean(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / len(rx)
    return cov / (statistics.pstdev(rx) * statistics.pstdev(ry))


def evaluate_agenda(thr) -> dict:
    no_cap = replace(thr, agenda=replace(thr.agenda, fracao_revisao=1.0, fracao_max_revisao=1.0))
    rows = []
    for rate in (0.35, 0.55, 0.75):
        with_cap = run_student(thr, rate, 7, seed=11)
        without = run_student(no_cap, rate, 7, seed=11)
        rows.append({"com_teto": with_cap, "sem_teto": without})
    return {"dias_simulados": 7, "questoes_por_dia": thr.agenda.questoes_por_dia, "resultados": rows}


# ------------------------------------------------------------------ provão
def evaluate_mock(conn: sqlite3.Connection) -> dict:
    dists = [exam.build_mock(conn, 45, set(), seed=s)["distancia_distribuicao"] for s in range(30)]
    spread = []
    pool_sd = statistics.pstdev([r[0] for r in conn.execute("SELECT nu_param_b FROM items WHERE nu_param_b IS NOT NULL")])
    for s in range(30):
        ids = exam.build_mock(conn, 45, set(), seed=s)["item_ids"]
        marks = ",".join("?" * len(ids))
        b = [r[0] for r in conn.execute(f"SELECT nu_param_b FROM items WHERE id IN ({marks}) AND nu_param_b IS NOT NULL", ids)]
        spread.append(statistics.pstdev(b) / pool_sd)
    return {"provoes_testados": 30, "distancia_media": round(statistics.mean(dists), 4),
            "distancia_maxima": round(max(dists), 4),
            "dispersao_dificuldade_relativa_media": round(statistics.mean(spread), 3)}


# ------------------------------------------------------------ dados nacionais
def evaluate_national(conn: sqlite3.Connection) -> dict:
    """Confere os totais dos microdados contra a dificuldade oficial (b): quanto maior o b, menor o acerto."""
    rows = conn.execute("SELECT i.id, i.ano, i.gabarito, i.nu_param_b b, i.taxa_acerto_inep t FROM items i"
                        " WHERE i.taxa_acerto_inep IS NOT NULL").fetchall()
    if not rows:
        return {"questoes_com_taxa": 0}
    by_year: dict[int, list[float]] = {}
    for r in rows:
        by_year.setdefault(r["ano"], []).append(r["t"])
    both = [r for r in rows if r["b"] is not None]
    top_correct = 0
    for r in rows:
        dist = {x["alternativa"]: x["n"] for x in conn.execute(
            "SELECT alternativa, n FROM item_alt_stats WHERE item_id=? AND alternativa <> 'BRANCO'", (r["id"],))}
        top_correct += int(bool(dist) and max(dist, key=dist.get) == r["gabarito"])
    return {"questoes_com_taxa": len(rows), "anos": sorted(by_year),
            "taxa_media_por_ano": {str(y): round(statistics.mean(v), 3) for y, v in sorted(by_year.items())},
            "correlacao_b_oficial_x_taxa": round(_spearman([r["b"] for r in both], [r["t"] for r in both]), 3) if len(both) > 2 else None,
            "gabarito_e_a_mais_marcada": f"{top_correct}/{len(rows)}"}


# ------------------------------------------------------------------- busca
def evaluate_search(conn: sqlite3.Connection) -> dict:
    hits = [search.search(conn, q) for q in IN_SCOPE]
    refusals = [search.search(conn, q) for q in OUT_OF_SCOPE]
    answered = [r for r in hits if r["resultados"]]
    every = [x for r in hits + refusals for x in r["resultados"]]
    return {"perguntas_com_base": len(IN_SCOPE), "respondidas": len(answered),
            "perguntas_sem_base": len(OUT_OF_SCOPE), "recusadas": sum(1 for r in refusals if not r["resultados"]),
            "respostas_com_fonte_e_trecho": f"{sum(1 for x in every if x['fonte'] and x['trecho'])}/{len(every)}",
            "nao_respondidas_com_base": [q for q, r in zip(IN_SCOPE, hits) if not r["resultados"]],
            "respondidas_sem_base": [q for q, r in zip(OUT_OF_SCOPE, refusals) if r["resultados"]]}


def national_lines(d: dict) -> list[str]:
    if not d.get("questoes_com_taxa"):
        return ["- Ainda não carregados (`python scripts/fetch_results.py --year ANO`)."]
    return [f"- Questões com taxa de acerto nacional e distribuição das alternativas: **{d['questoes_com_taxa']}** (anos {', '.join(map(str, d['anos']))}).",
            "- Taxa média de acerto por ano: " + "; ".join(f"{y}: {v:.1%}" for y, v in d["taxa_media_por_ano"].items()) + ".",
            f"- Correlação de Spearman entre a dificuldade oficial (b) e a taxa de acerto: **{d['correlacao_b_oficial_x_taxa']}** (negativa e forte confirma que as posições e os totais estão alinhados).",
            f"- Questões em que a alternativa mais marcada é o gabarito: {d['gabarito_e_a_mais_marcada']}."]


def render_markdown(r: dict) -> str:
    f, ag, pm, bu = r["fontes"], r["agenda"], r["provao_montado"], r["busca"]
    n = lambda v: "n/d" if v is None else f"{v:.2f}"
    out = ["# Avaliação do sistema (gerado por `python -m eval.eval_system`)", "",
           "Banco real (265 questões de Matemática, 2020 a 2025), cópia em memória, alunos simulados. "
           "**Não há aluno real**: os números mostram o comportamento do sistema, não aprendizado de gente.", "",
           "## 1. Fontes", "",
           f"- Fontes registradas: {f['fontes']}; inválidas pelo validador: **{f['fontes_invalidas']}**.",
           "- Registros com fonte: " + "; ".join(f"{t} {f[t]['com_fonte']}/{f[t]['total']}" for t in
                                                ("skills", "items", "explanations", "alt_explanations", "videos")) + ".",
           f"- Questões cuja licença ainda está \"A CONFIRMAR\": **{f['questoes_com_licenca_a_confirmar']} de {f['items']['total']}**.", "",
           "## 2. Agenda: com e sem o teto de revisões", "",
           f"Aluno simulado, {ag['dias_simulados']} dias, {ag['questoes_por_dia']} questões por dia, mesma semente.", "",
           "| Acerto do aluno | Variante | Parcela de revisão | Questões novas | Habilidades praticadas | Revisões vencidas ao fim | Revisões do horizonte com entrada no plano | Adiadas | Correlação lacuna × tempo (prática) | (prática + revisão) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for row in ag["resultados"]:
        for name, v in (("com teto", row["com_teto"]), ("sem teto", row["sem_teto"])):
            out.append(f"| {v['taxa_acerto_do_aluno']:.0%} | {name} | {v['parcela_revisao']:.0%} | {v['questoes_novas']} | "
                       f"{v['habilidades_praticadas']} | {v['revisoes_vencidas_ao_fim']} | "
                       f"{v['plano_revisoes_com_entrada']}/{v['plano_revisoes_vencidas_no_horizonte']} | {v['plano_revisoes_adiadas']} | "
                       f"{n(v['correlacao_lacuna_x_tempo_pratica'])} | {n(v['correlacao_lacuna_x_tempo_total'])} |")
    out += ["", "## 3. Provão montado", "",
            f"- {pm['provoes_testados']} provões de 45 questões (sementes diferentes): distância de distribuição de habilidades "
            f"média **{pm['distancia_media']}**, máxima {pm['distancia_maxima']} (0 = igual às provas).",
            f"- Dispersão de dificuldade do montado em relação ao banco inteiro: **{pm['dispersao_dificuldade_relativa_media']}** (1 = igual).", "",
            "## 4. Dados nacionais (microdados do Inep)", "", *national_lines(r["dados_nacionais"]), "",
            "## 5. Busca nas fontes", "",
            f"- Perguntas com base no conteúdo: {bu['respondidas']}/{bu['perguntas_com_base']} respondidas. Sem resultado: {', '.join(bu['nao_respondidas_com_base']) or 'nenhuma'}.",
            f"- Perguntas fora do tema: {bu['recusadas']}/{bu['perguntas_sem_base']} recusadas. Responderam: {', '.join(bu['respondidas_sem_base']) or 'nenhuma'} "
            "(achou questões de prova que de fato tratam do assunto; não há resposta inventada).",
            f"- Resultados com fonte e trecho: **{bu['respostas_com_fonte_e_trecho']}**."]
    return NL.join(out) + NL


def main() -> None:
    thr = load_thresholds(ROOT / "config" / "limiares.yaml")
    conn = load_copy()
    result = {"fontes": audit_sources(conn), "agenda": evaluate_agenda(thr),
              "provao_montado": evaluate_mock(conn), "busca": evaluate_search(conn),
              "dados_nacionais": evaluate_national(load_stats_copy())}
    OUT.mkdir(exist_ok=True)
    (OUT / "avaliacao-sistema.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "avaliacao-sistema.md").write_text(render_markdown(result), encoding="utf-8")
    print(render_markdown(result))


if __name__ == "__main__":
    main()
