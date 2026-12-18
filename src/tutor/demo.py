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
    for table in ("attempts", "student_skill", "student_global", "review_queue", "study_plan",
                  "mock_exam_items", "mock_exams", "essays"):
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


def build_public_db(src_path: str, out_path: str) -> dict:
    """Cópia do banco para hospedagem pública SEM o conteúdo das questões (D27).

    Mantém o que é dado nosso ou fato (habilidades da Matriz, ano, número, gabarito, dificuldade, taxa de
    acerto e distribuição das alternativas, fontes) e esvazia o que é texto da prova: enunciado, alternativas
    e caminho da imagem. Apaga também o índice de busca (que guarda o texto das questões) e as explicações
    geradas (derivam do texto). Confere, no arquivo final, que nenhum enunciado original sobrou."""
    import os

    if os.path.exists(out_path):
        raise FileExistsError(f"{out_path} já existe; apague antes de gerar de novo")
    src = sqlite3.connect(src_path)
    originals = [r[0] for r in src.execute("SELECT enunciado FROM items") if r[0] and len(r[0]) >= 40]
    out = sqlite3.connect(out_path)
    src.backup(out)
    src.close()
    out.execute("DROP TABLE IF EXISTS search_fts")
    out.execute("DROP TABLE IF EXISTS search_meta")
    for table in ("alt_explanations", "explanations", "attempts", "student_skill", "student_global",
                  "review_queue", "study_plan", "mock_exam_items", "mock_exams", "essays"):
        out.execute(f"DELETE FROM {table}")
    out.execute("UPDATE items SET enunciado = '', alternativas = '{}', imagem_path = NULL, elo_dificuldade = NULL")
    out.commit()
    out.execute("VACUUM")
    out.close()
    data = open(out_path, "rb").read()
    leaked = [t for t in originals if t[:40].encode("utf-8") in data or t[:40].encode("latin-1", "ignore") in data]
    if leaked:
        os.remove(out_path)
        raise RuntimeError(f"{len(leaked)} enunciados ainda aparecem no arquivo; geração cancelada")
    return {"questoes": len(originals), "arquivo": out_path, "bytes": len(data)}
