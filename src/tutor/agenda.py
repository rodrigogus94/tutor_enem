"""Agenda dinâmica: plano de estudo de N dias (padrão 7), replanejado ao fim de cada dia.

Entradas: o estado do aluno no banco (domínio por habilidade, caderno de erros).
Saída: para cada dia, as revisões, a prática por habilidade e o tempo estimado.

Regras (todas as quantidades vêm de `config/limiares.yaml`, seção `agenda`):
- Revisões vencidas nunca somem: o atraso é espalhado pelos dias, com meta de uma fração
  do dia e teto duro. O que passar do teto aparece em `adiadas`, e não é escondido.
- A prática vai para onde há mais lacuna: peso = frequência da habilidade nas provas
  importadas x (1 - domínio), dividido por (1 + o que já foi alocado), em blocos de
  poucas questões seguidas por habilidade e com máximo por habilidade em cada dia. É a mesma ideia da sessão (D13), aplicada à semana.
- Habilidade com domínio baixo ganha uma entrada de explicação antes da prática.
- O plano é calculado do estado atual, então replanejar é recalcular: não há estado
  escondido. O que já passou é fechado (marca `feito`) antes de o futuro ser refeito.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from datetime import date, timedelta

from tutor.config import Thresholds
from tutor.engine.spaced import review_quota
from tutor.session import StudySession


def _unseen_by_skill(session: StudySession) -> Counter:
    seen = session.tutor.items_seen
    return Counter(sk for item, sk in session._item_skill.items() if item not in seen)


def build_plan(conn: sqlite3.Connection, thr: Thresholds, start: date) -> dict:
    """Calcula o plano de `start` até `start + dias - 1`. Não grava nada."""
    a = thr.agenda
    session = StudySession(conn, thr, today=start)
    tutor = session.tutor

    total_items = Counter(session._item_skill.values())
    mean_items = sum(total_items.values()) / max(1, len(total_items))
    freq = {s: total_items[s] / mean_items for s in tutor.skills}
    gap = {s: 1.0 - tutor.mastery(s) for s in tutor.skills}
    action = {s: tutor.next_action(s) for s in tutor.skills}
    room = _unseen_by_skill(session)              # questões novas disponíveis por habilidade
    usable = [s for s in tutor.available_skills() if room[s] > 0]

    # atraso de revisões: (data de vencimento, item), do mais antigo ao mais novo
    horizon_end = start + timedelta(days=a.dias - 1)
    queue = [(date.fromisoformat(r["proxima_revisao"]), r["item_id"]) for r in conn.execute(
        "SELECT item_id, proxima_revisao FROM review_queue ORDER BY proxima_revisao, item_id")]
    pending = [(d, i) for d, i in queue if d <= horizon_end]

    allocated: Counter = Counter()
    explained: set[str] = set()
    days: list[dict] = []
    for k in range(a.dias):
        day = start + timedelta(days=k)
        # --- revisões
        done_rev = session._done_today("revisao") if k == 0 else 0
        done_all = session._done_today() if k == 0 else 0
        quota = review_quota(len(pending), a.questoes_por_dia, a.fracao_revisao,
                             a.fracao_max_revisao, a.dias - k)
        quota = max(0, quota - done_rev)
        today_pool = [(d, i) for d, i in pending if d <= day]
        chosen = today_pool[:quota]
        chosen_ids = {i for _, i in chosen}
        pending = [(d, i) for d, i in pending if i not in chosen_ids]

        # --- prática: uma questão por vez, sempre na habilidade de maior prioridade
        slots = max(0, a.questoes_por_dia - len(chosen) - done_all)
        today_alloc: Counter = Counter()
        while slots > 0:
            options = [s for s in usable
                       if today_alloc[s] < a.max_por_habilidade_dia and allocated[s] < room[s]]
            if not options:
                break
            best = max(options, key=lambda s: (
                freq[s] * gap[s] / (1 + allocated[s]), -tutor.skills.index(s)))
            # em blocos: poucas habilidades por dia, em vez de uma questão de cada assunto
            block = min(a.bloco_por_habilidade, slots, a.max_por_habilidade_dia - today_alloc[best],
                        room[best] - allocated[best])
            allocated[best] += block
            today_alloc[best] += block
            slots -= block

        entries: list[dict] = []
        for s in sorted(today_alloc, key=lambda s: tutor.skills.index(s)):
            if action[s] == "explicar" and s not in explained:
                explained.add(s)
                entries.append({"tipo": "explicacao", "skill": s, "quantidade": 1,
                                "duracao_min": a.minutos_explicacao})
            entries.append({
                "tipo": "pratica" if action[s] == "avancar" else "reforco", "skill": s,
                "quantidade": today_alloc[s], "duracao_min": today_alloc[s] * a.minutos_por_questao})
        n_practice = sum(today_alloc.values())
        minutes = (len(chosen) + n_practice) * a.minutos_por_questao + sum(
            e["duracao_min"] for e in entries if e["tipo"] == "explicacao")
        days.append({
            "data": day.isoformat(), "revisoes": [i for _, i in chosen], "entradas": entries,
            "questoes": len(chosen) + n_practice, "minutos": minutes,
        })

    per_skill: Counter = Counter()
    for d in days:
        for e in d["entradas"]:
            per_skill[e["skill"]] += e["duracao_min"]
    return {
        "inicio": start.isoformat(), "dias": days, "adiadas": [i for _, i in pending],
        "minutos_por_habilidade": dict(per_skill),
        "dominio": {s: round(tutor.mastery(s), 3) for s in tutor.skills},
    }


# ---------------------------------------------------------------- persistência
def _skill_row(conn: sqlite3.Connection, key: str) -> int:
    area, codigo = key.split("-", 1)
    return conn.execute("SELECT id FROM skills WHERE area=? AND codigo=?", (area, codigo)).fetchone()[0]


def close_days(conn: sqlite3.Connection, before: date) -> int:
    """Marca `feito` nas entradas dos dias anteriores a `before`, conforme as tentativas
    registradas naquele dia. Explicação conta como feita se houve prática na habilidade."""
    rows = conn.execute(
        "SELECT id, data, skill_id, tipo, quantidade FROM study_plan WHERE data < ? AND feito = 0",
        (before.isoformat(),)).fetchall()
    closed = 0
    for r in rows:
        if r["tipo"] == "revisao":
            done = conn.execute(
                "SELECT COUNT(*) FROM attempts WHERE substr(criado_em,1,10)=? AND contexto='revisao'",
                (r["data"],)).fetchone()[0]
        else:
            done = conn.execute(
                "SELECT COUNT(*) FROM attempts WHERE substr(criado_em,1,10)=? AND skill_id=?"
                " AND contexto='sessao'", (r["data"], r["skill_id"])).fetchone()[0]
        need = 1 if r["tipo"] == "explicacao" else r["quantidade"]
        if done >= need:
            conn.execute("UPDATE study_plan SET feito=1 WHERE id=?", (r["id"],))
            closed += 1
    conn.commit()
    return closed


def save_plan(conn: sqlite3.Connection, thr: Thresholds, plan: dict) -> int:
    """Grava o plano em `study_plan`, trocando tudo o que existia de `inicio` em diante."""
    mpq = thr.agenda.minutos_por_questao
    conn.execute("DELETE FROM study_plan WHERE data >= ?", (plan["inicio"],))
    n = 0
    for d in plan["dias"]:
        if d["revisoes"]:
            conn.execute(
                "INSERT INTO study_plan (data, skill_id, tipo, duracao_min, quantidade) VALUES (?,?,?,?,?)",
                (d["data"], None, "revisao", len(d["revisoes"]) * mpq, len(d["revisoes"])))
            n += 1
        for e in d["entradas"]:
            conn.execute(
                "INSERT INTO study_plan (data, skill_id, tipo, duracao_min, quantidade) VALUES (?,?,?,?,?)",
                (d["data"], _skill_row(conn, e["skill"]), e["tipo"], e["duracao_min"], e["quantidade"]))
            n += 1
    conn.commit()
    return n


def replan(conn: sqlite3.Connection, thr: Thresholds, start: date) -> dict:
    """Fecha os dias anteriores a `start`, recalcula o plano a partir do estado atual e grava.

    Ao fim do dia D, chame com `start = D + 1`. Para montar o primeiro plano, com `start = hoje`."""
    close_days(conn, start)
    plan = build_plan(conn, thr, start)
    save_plan(conn, thr, plan)
    return plan


def load_plan(conn: sqlite3.Connection, day: date) -> list[dict]:
    """Entradas gravadas para um dia (para a interface)."""
    return [dict(r) for r in conn.execute(
        "SELECT p.tipo, p.duracao_min, p.quantidade, p.feito, s.area, s.codigo, s.descricao"
        " FROM study_plan p LEFT JOIN skills s ON s.id = p.skill_id WHERE p.data = ?"
        " ORDER BY p.id", (day.isoformat(),))]


def total_minutes(plan: dict) -> int:
    return sum(d["minutos"] for d in plan["dias"])


__all__ = ["build_plan", "save_plan", "replan", "close_days", "load_plan", "total_minutes"]
