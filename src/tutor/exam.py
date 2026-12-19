"""Provão: simulado cronometrado, com relatório por habilidade.

Três modos, todos decididos pelo motor (nunca por modelo de linguagem):
- `oficial`: as questões da área escolhida em um ano do Inep, na ordem original, sem alteração
  (as anuladas ficam de fora; ver FONTES.md);
- `montado`: questões que o aluno ainda não viu, com a distribuição de habilidades próxima
  à das provas importadas e dificuldades misturadas;
- `diagnostico`: o mesmo montado, mas curto e com habilidades diferentes (serve desde o 1º dia).

Tempo: o Edital do Enem 2023 (item 3.5) dá 5 h para o 2º dia, que tem 2 provas de 45
questões. O tempo do provão é proporcional: `dia_minutos / dia_questoes` por questão.
O provão é de UMA área por vez (Linguagens, Humanas, Natureza ou Matemática, D41), não "um dia de Enem" inteiro.
A nota é a porcentagem de acertos. A nota TRI do Inep não é reproduzível e não é estimada.
"""
from __future__ import annotations

import json
import math
import random
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from tutor.agenda import replan
from tutor.config import Thresholds
from tutor.session import StudySession

AREA = "MT"


class ExamError(ValueError):
    pass


# ------------------------------------------------------------- montagem
def reference_shares(conn: sqlite3.Connection, area: str = AREA) -> dict[int, float]:
    """Fração de questões de cada habilidade em todas as provas importadas."""
    rows = conn.execute("SELECT skill_id, COUNT(*) n FROM items WHERE area=? GROUP BY skill_id", (area,))
    counts = {r["skill_id"]: r["n"] for r in rows}
    total = sum(counts.values()) or 1
    return {k: v / total for k, v in counts.items()}


def distribution_distance(conn: sqlite3.Connection, item_ids: list[int], area: str = AREA) -> float:
    """Distância de variação total entre a distribuição de habilidades do provão e a de
    referência (0 = idêntica, 1 = disjunta)."""
    ref = reference_shares(conn, area)
    if not item_ids:
        return 1.0
    marks = ",".join("?" * len(item_ids))
    got = Counter(r[0] for r in conn.execute(f"SELECT skill_id FROM items WHERE id IN ({marks})", item_ids))
    n = sum(got.values())
    keys = set(ref) | set(got)
    return 0.5 * sum(abs(ref.get(k, 0.0) - got.get(k, 0) / n) for k in keys)


def official_items(conn: sqlite3.Connection, year: int, area: str = AREA) -> list[int]:
    ids = [r[0] for r in conn.execute(
        "SELECT id FROM items WHERE area=? AND ano=? ORDER BY numero_questao", (area, year))]
    if not ids:
        raise ExamError(f"não há questões de {area} importadas para {year}")
    return ids


def build_mock(conn: sqlite3.Connection, n: int, avoid: set[int], seed: int = 0,
               area: str = AREA) -> dict:
    """Escolhe `n` questões. Prefere as que não estão em `avoid`; se faltarem, completa com as
    repetidas e informa quantas são (`repetidas`)."""
    rng = random.Random(seed)
    rows = conn.execute(
        "SELECT id, skill_id, nu_param_b FROM items WHERE area=? ORDER BY id", (area,)).fetchall()
    if n > len(rows):
        raise ExamError(f"o banco tem só {len(rows)} questões de {area}; pediu {n}")
    shares = reference_shares(conn, area)

    def pick(pool: list[sqlite3.Row], count: int) -> list[int]:
        """`count` questões de uma habilidade, espalhadas pelas dificuldades (um sorteio por faixa)."""
        pool = sorted(pool, key=lambda r: (r["nu_param_b"] if r["nu_param_b"] is not None else 1.88, r["id"]))
        if count >= len(pool):
            return [r["id"] for r in pool]
        out = []
        for k in range(count):
            lo, hi = k * len(pool) // count, (k + 1) * len(pool) // count
            out.append(pool[rng.randrange(lo, max(hi, lo + 1))]["id"])
        return out

    def allocate(source: list[sqlite3.Row], need: int) -> list[int]:
        by_skill: dict[int, list[sqlite3.Row]] = defaultdict(list)
        for r in source:
            by_skill[r["skill_id"]].append(r)
        got: Counter = Counter()
        for _ in range(need):
            options = [s for s in by_skill if got[s] < len(by_skill[s])]
            if not options:
                break
            best = max(options, key=lambda s: (shares.get(s, 0) * need - got[s], -s))
            got[best] += 1
        chosen: list[int] = []
        for s, k in got.items():
            chosen += pick(by_skill[s], k)
        return chosen

    fresh = [r for r in rows if r["id"] not in avoid]
    chosen = allocate(fresh, min(n, len(fresh)))
    repeated = 0
    if len(chosen) < n:
        used = set(chosen)
        rest = [r for r in rows if r["id"] not in used]
        extra = allocate(rest, n - len(chosen))
        repeated = len(extra)
        chosen += extra
    rng.shuffle(chosen)
    return {"item_ids": chosen, "repetidas": repeated,
            "distancia_distribuicao": round(distribution_distance(conn, chosen, area), 4)}


# ------------------------------------------------------------ ciclo de vida
def _seen_items(conn: sqlite3.Connection, area: str = AREA) -> set[int]:
    seen = {r[0] for r in conn.execute("SELECT DISTINCT item_id FROM attempts")}
    seen |= {r[0] for r in conn.execute("SELECT DISTINCT item_id FROM mock_exam_items")}
    return seen


def time_limit_min(thr: Thresholds, n_questions: int) -> int:
    return math.ceil(n_questions * thr.provao.dia_minutos / thr.provao.dia_questoes)


def open_exam(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM mock_exams WHERE fim IS NULL ORDER BY id DESC LIMIT 1").fetchone()


def start_exam(conn: sqlite3.Connection, thr: Thresholds, modo: str, now: datetime, *,
               year: int | None = None, n: int | None = None, seed: int | None = None, area: str = AREA) -> dict:
    if area not in ("LC", "CH", "CN", "MT"):
        raise ExamError(f"área inválida: {area!r}")
    if open_exam(conn) is not None:
        raise ExamError("já existe um provão em andamento; termine-o antes de começar outro")
    info: dict = {}
    if modo == "oficial":
        if year is None:
            raise ExamError("informe o ano da prova oficial")
        ids = official_items(conn, year, area)
    elif modo in ("montado", "diagnostico"):
        size = n or (thr.provao.questoes_montado if modo == "montado" else thr.provao.questoes_diagnostico)
        built = build_mock(conn, size, _seen_items(conn, area), seed if seed is not None else now.toordinal(), area)
        ids, info = built["item_ids"], {k: built[k] for k in ("repetidas", "distancia_distribuicao")}
    else:
        raise ExamError(f"modo inválido: {modo!r}")
    limit = time_limit_min(thr, len(ids))
    cur = conn.execute(
        "INSERT INTO mock_exams (modo, data, ano, inicio, limite_min, area) VALUES (?,?,?,?,?,?)",
        (modo, now.date().isoformat(), year if modo == "oficial" else None,
         now.isoformat(timespec="seconds"), limit, area))
    exam_id = int(cur.lastrowid)
    conn.executemany("INSERT INTO mock_exam_items (mock_exam_id, item_id, ordem) VALUES (?,?,?)",
                     [(exam_id, i, k) for k, i in enumerate(ids, 1)])
    conn.commit()
    return {"id": exam_id, "modo": modo, "ano": year, "area": area, "limite_min": limit, "questoes": len(ids), **info}


def _exam(conn: sqlite3.Connection, exam_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM mock_exams WHERE id=?", (exam_id,)).fetchone()
    if row is None:
        raise ExamError(f"provão inexistente: {exam_id}")
    return row


def deadline(exam: sqlite3.Row) -> datetime:
    return datetime.fromisoformat(exam["inicio"]) + timedelta(minutes=exam["limite_min"])


def view_exam(conn: sqlite3.Connection, exam_id: int, now: datetime) -> dict:
    """O que a interface mostra: questões na ordem, o que já foi marcado, tempo restante.
    Nunca inclui o gabarito."""
    exam = _exam(conn, exam_id)
    items = [{"ordem": r["ordem"], "item_id": r["item_id"], "marcada": r["marcada"],
              "ano": r["ano"], "numero": r["numero_questao"], "imagem": r["imagem_path"], "area": r["area"]}
             for r in conn.execute(
        "SELECT m.ordem, m.item_id, m.marcada, i.ano, i.area, i.numero_questao, i.imagem_path"
        " FROM mock_exam_items m JOIN items i ON i.id = m.item_id WHERE m.mock_exam_id=? ORDER BY m.ordem",
        (exam_id,))]
    remaining = max(0, int((deadline(exam) - now).total_seconds())) if exam["fim"] is None else 0
    return {"id": exam_id, "modo": exam["modo"], "ano": exam["ano"], "area": exam["area"], "limite_min": exam["limite_min"],
            "segundos_restantes": remaining, "encerrado": exam["fim"] is not None, "itens": items}


def submit(conn: sqlite3.Connection, exam_id: int, item_id: int, marked: str | None,
           now: datetime) -> int:
    """Grava (ou apaga, com `marked=None`) a marcação. Devolve os segundos restantes."""
    exam = _exam(conn, exam_id)
    if exam["fim"] is not None:
        raise ExamError("este provão já foi encerrado")
    if now > deadline(exam):
        raise ExamError("tempo esgotado")
    if marked is not None and marked not in "ABCDE":
        raise ExamError(f"alternativa inválida: {marked!r}")
    cur = conn.execute("UPDATE mock_exam_items SET marcada=? WHERE mock_exam_id=? AND item_id=?",
                       (marked, exam_id, item_id))
    if cur.rowcount == 0:
        raise ExamError("a questão não pertence a este provão")
    conn.commit()
    return max(0, int((deadline(exam) - now).total_seconds()))


# ---------------------------------------------------------------- relatório
def finish_exam(conn: sqlite3.Connection, thr: Thresholds, exam_id: int, now: datetime) -> dict:
    """Encerra o provão: aplica as respostas ao motor (Elo, BKT, caderno de erros), monta o
    relatório e replaneja a agenda a partir de amanhã. Em branco não é evidência: não entra no motor."""
    exam = _exam(conn, exam_id)
    if exam["fim"] is not None:
        raise ExamError("este provão já foi encerrado")
    session = StudySession(conn, thr, today=now.date())
    rows = conn.execute(
        "SELECT m.item_id, m.marcada, m.ordem, i.gabarito, i.skill_id, i.taxa_acerto_inep"
        " FROM mock_exam_items m JOIN items i ON i.id = m.item_id WHERE m.mock_exam_id=? ORDER BY m.ordem",
        (exam_id,)).fetchall()
    key = {r["id"]: f"{r['area']}-{r['codigo']}" for r in conn.execute("SELECT id, area, codigo FROM skills")}
    desc = {key[r["id"]]: r["descricao"] for r in conn.execute("SELECT id, descricao FROM skills")}
    before = {s: session.tutor.mastery(s) for s in session.tutor.skills}

    per: dict[str, dict] = defaultdict(lambda: {"questoes": 0, "acertos": 0, "em_branco": 0})
    wrong_marks: Counter = Counter()
    for r in rows:
        sk = key[r["skill_id"]]
        per[sk]["questoes"] += 1
        if r["marcada"] is None:
            per[sk]["em_branco"] += 1
            continue
        fb = session.answer(r["item_id"], r["marcada"], context="provao")
        if fb["correta"]:
            per[sk]["acertos"] += 1
        else:
            wrong_marks[r["marcada"]] += 1

    total, hits = len(rows), sum(v["acertos"] for v in per.values())
    blank = sum(v["em_branco"] for v in per.values())
    skills = []
    for sk, v in per.items():
        skills.append({"skill": sk, "descricao": desc.get(sk, ""), **v,
                       "taxa": round(v["acertos"] / v["questoes"], 3),
                       "dominio_antes": round(before.get(sk, 0.0), 3),
                       "dominio_depois": round(session.tutor.mastery(sk), 3)})
    skills.sort(key=lambda s: (s["taxa"], -s["questoes"], s["skill"]))
    national = [r["taxa_acerto_inep"] for r in rows]
    nacional = round(sum(national) / total, 3) if total and all(x is not None for x in national) else None
    report = {
        "id": exam_id, "modo": exam["modo"], "ano": exam["ano"], "area": exam["area"], "questoes": total, "acertos": hits,
        "em_branco": blank, "nota_pct": round(100 * hits / total, 1) if total else 0.0,
        "taxa_nacional": nacional,
        "taxa_nacional_nota": None if nacional is not None else
            "indisponível para estas questões: a taxa de acerto dos participantes não foi carregada (scripts/fetch_results.py)",
        "mais_fracas": [s for s in skills if s["taxa"] < 1.0][:5],
        "por_habilidade": skills,
        "alternativas_erradas_mais_marcadas": dict(wrong_marks.most_common(3)),
        "nota_tri": "não estimada: a nota TRI do Inep não é reproduzível",
        "duracao_min": round((now - datetime.fromisoformat(exam["inicio"])).total_seconds() / 60, 1),
    }
    conn.execute("UPDATE mock_exams SET fim=?, nota_por_area=? WHERE id=?",
                 (now.isoformat(timespec="seconds"), json.dumps({exam["area"]: report}, ensure_ascii=False), exam_id))
    conn.commit()
    replan(conn, thr, now.date() + timedelta(days=1))
    report["agenda_replanejada"] = True
    return report


def load_report(conn: sqlite3.Connection, exam_id: int) -> dict:
    exam = _exam(conn, exam_id)
    if not exam["nota_por_area"]:
        raise ExamError("este provão ainda não tem relatório")
    return json.loads(exam["nota_por_area"])[exam["area"]]


def history(conn: sqlite3.Connection) -> list[dict]:
    out = []
    for r in conn.execute("SELECT id, modo, data, ano, area, nota_por_area FROM mock_exams WHERE fim IS NOT NULL ORDER BY id"):
        rep = json.loads(r["nota_por_area"])[r["area"]]
        out.append({"id": r["id"], "modo": r["modo"], "data": r["data"], "ano": r["ano"], "area": r["area"],
                    "nota_pct": rep["nota_pct"], "questoes": rep["questoes"]})
    return out


# ---------------------------------------------------------------- prontidão
def readiness(conn: sqlite3.Connection, thr: Thresholds, area: str = AREA) -> dict:
    """Sugere o provão quando há cobertura mínima das habilidades e o desempenho se estabilizou.

    Estabilidade (aproximação, sem histórico de domínio): a taxa de acerto das últimas N
    respostas difere da taxa das N anteriores em até `variacao_estavel`."""
    p = thr.provao
    skills = conn.execute("SELECT COUNT(*) FROM skills WHERE area=?", (area,)).fetchone()[0]
    covered = conn.execute(
        "SELECT COUNT(*) FROM (SELECT a.skill_id FROM attempts a JOIN skills s ON s.id = a.skill_id WHERE s.area=?"
        " GROUP BY a.skill_id HAVING COUNT(*) >= ?)", (area, p.tentativas_minimas)).fetchone()[0]
    coverage = covered / skills if skills else 0.0
    acc = [r[0] for r in conn.execute(
        "SELECT a.acertou FROM attempts a JOIN skills s ON s.id = a.skill_id WHERE s.area=? ORDER BY a.id", (area,))]
    w = p.janela_estabilidade
    stable: bool | None = None
    if len(acc) >= 2 * w:
        recent, prev = sum(acc[-w:]) / w, sum(acc[-2 * w:-w]) / w
        stable = abs(recent - prev) <= p.variacao_estavel
    reasons = []
    if coverage < p.cobertura_minima:
        reasons.append(f"cobertura de habilidades {coverage:.0%}, abaixo de {p.cobertura_minima:.0%}")
    if stable is None:
        reasons.append(f"poucas respostas para medir estabilidade (precisa de {2 * w})")
    elif not stable:
        reasons.append("o desempenho ainda está mudando")
    return {"pronto": not reasons, "cobertura": round(coverage, 3), "estavel": stable, "motivos": reasons}
