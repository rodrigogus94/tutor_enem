"""Modo demonstração: perfil de aluno de exemplo, sempre o mesmo, só em memória.

Simula alguns dias de estudo de um aluno que acerta cerca de 45% (sementeado, então o
resultado é idêntico a cada reinício). Serve para a demo já ter caderno de erros,
domínio variado e agenda com sentido, sem gravar dado de ninguém.
"""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta

from tutor.config import Thresholds
from tutor.session import StudySession

LETTERS = "ABCDE"


def seed_demo_profile(conn: sqlite3.Connection, thr: Thresholds, today: date,
                      days: int = 4, hit_rate: float = 0.45, seed: int = 2026) -> int:
    """Responde `days` dias de sessão (terminando na véspera de `today`). Devolve o nº de respostas."""
    for table in ("attempts", "student_skill", "student_global", "review_queue", "study_plan"):
        conn.execute(f"DELETE FROM {table}")
    conn.execute("UPDATE items SET elo_dificuldade = NULL")
    conn.commit()
    rng = random.Random(seed)
    answered = 0
    for k in range(days, 0, -1):
        s = StudySession(conn, thr, today=today - timedelta(days=k))
        done = 0
        while done < thr.agenda.questoes_por_dia:
            step = s.next_step()
            if step is None:
                break
            if step["tipo"] == "explicacao":
                continue
            gab = conn.execute("SELECT gabarito FROM items WHERE id=?", (step["item_id"],)).fetchone()[0]
            if rng.random() < hit_rate:
                marked = gab
            else:
                marked = rng.choice([x for x in LETTERS if x != gab])
            s.answer(step["item_id"], marked, time_s=float(rng.randint(60, 240)))
            done += 1
            answered += 1
    return answered
