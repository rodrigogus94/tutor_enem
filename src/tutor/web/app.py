"""API e interface web local do tutor.

Um aluno por instância (uso local). Nada sai da máquina: não há chamada de rede, e a
página não carrega fonte, script ou imagem de terceiros. Com `demo=True` o banco é
copiado para a memória, recebe um perfil de exemplo e nada é gravado em disco.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from tutor import db
from tutor.agenda import build_plan, replan
from tutor.config import load_thresholds
from tutor import exam as exam_mod
from tutor import search as search_mod
from tutor.demo import seed_demo_profile
from tutor.session import StudySession

STATIC = Path(__file__).resolve().parent / "static"
ROOT = Path(__file__).resolve().parents[3]


class Answer(BaseModel):
    item_id: int
    marcada: str
    tempo_s: float | None = None


class Replan(BaseModel):
    amanha: bool = False


class StartExam(BaseModel):
    modo: str
    ano: int | None = None


class Mark(BaseModel):
    item_id: int
    marcada: str | None = None


class _State:
    def __init__(self, db_path: Path, config_path: Path, demo: bool, today: date | None) -> None:
        self.db_path, self.demo, self.fixed_today = db_path, demo, today
        self.thr = load_thresholds(config_path)
        self.lock = threading.RLock()
        self.pending: dict | None = None
        self.open()

    def today(self) -> date:
        return self.fixed_today or date.today()

    def now(self) -> datetime:
        return datetime.combine(self.today(), datetime.now().time()) if self.fixed_today else datetime.now()

    def open(self) -> None:
        if self.demo:
            src = sqlite3.connect(str(self.db_path))
            self.conn = db.connect(":memory:", check_same_thread=False)
            src.backup(self.conn)
            src.close()
            db.init_db(self.conn)
            seed_demo_profile(self.conn, self.thr, self.today())
        else:
            self.conn = db.connect(str(self.db_path), check_same_thread=False)
            db.init_db(self.conn)
        self.session = StudySession(self.conn, self.thr, today=self.today())
        self.pending = None

    def fresh(self) -> StudySession:
        """Sessão nova na data de hoje (vira o dia sem reiniciar o servidor)."""
        if self.session.today != self.today():
            self.session = StudySession(self.conn, self.thr, today=self.today())
        return self.session


def create_app(db_path: str | Path | None = None, config_path: str | Path | None = None,
               data_dir: str | Path | None = None, demo: bool = False,
               today: date | None = None) -> FastAPI:
    data = Path(data_dir) if data_dir else ROOT / "data"
    st = _State(Path(db_path) if db_path else data / "db" / "tutor.db",
                Path(config_path) if config_path else ROOT / "config" / "limiares.yaml", demo, today)
    app = FastAPI(title="Tutor Enem", docs_url=None, redoc_url=None)
    images = data / "images"
    if images.is_dir():
        app.mount("/imagens", StaticFiles(directory=str(images)), name="imagens")

    def image_url(path: str | None) -> str | None:
        return "/imagens/" + Path(path).name if path else None

    def public_step(step: dict) -> dict:
        out = {k: step[k] for k in ("tipo", "skill", "habilidade", "fonte")}
        if step["tipo"] == "explicacao":
            out["videos"] = step.get("videos", [])
        else:
            r = st.conn.execute("SELECT id, ano, numero_questao, imagem_path FROM items WHERE id=?",
                                (step["item_id"],)).fetchone()
            out["item"] = {"id": r["id"], "ano": r["ano"], "numero": r["numero_questao"],
                           "imagem": image_url(r["imagem_path"])}      # sem gabarito
        return out

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/hoje")
    def hoje():
        with st.lock:
            s = st.fresh()
            return {**s.progress_today(), "demo": st.demo,
                    "habilidades_dominadas": sum(
                        1 for k in s.tutor.skills if s.tutor.mastery(k) >= st.thr.politica.limiar_dominio),
                    "habilidades": len(s.tutor.skills)}

    @app.get("/api/proximo")
    def proximo():
        with st.lock:
            s = st.fresh()
            if st.pending is None:
                step = s.next_step()
                if step is None:
                    return {"tipo": "fim"}
                st.pending = step
            return public_step(st.pending)

    @app.post("/api/continuar")
    def continuar():
        """Fecha a explicação (ou pula o passo atual) e libera o próximo."""
        with st.lock:
            if st.pending is not None and st.pending["tipo"] == "explicacao":
                st.pending = None
            return {"ok": True}

    @app.post("/api/responder")
    def responder(a: Answer):
        with st.lock:
            s = st.fresh()
            if st.pending is None or st.pending.get("item_id") != a.item_id:
                raise HTTPException(409, "esta não é a questão em andamento")
            try:
                fb = s.answer(a.item_id, a.marcada, a.tempo_s)
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            st.pending = None
            fb["imagem"] = image_url(fb["imagem"])
            return fb

    @app.get("/api/dominio")
    def dominio():
        with st.lock:
            s = st.fresh()
            rows = st.conn.execute("SELECT area, codigo, descricao FROM skills ORDER BY id").fetchall()
            return [{"skill": f"{r['area']}-{r['codigo']}", "codigo": r["codigo"], "descricao": r["descricao"],
                     "dominio": round(s.tutor.mastery(f"{r['area']}-{r['codigo']}"), 3)}
                    for r in rows if f"{r['area']}-{r['codigo']}" in s.tutor.skills]

    @app.get("/api/plano")
    def plano():
        with st.lock:
            plan = build_plan(st.conn, st.thr, st.today())
            descr = {f"{r['area']}-{r['codigo']}": r["descricao"]
                     for r in st.conn.execute("SELECT area, codigo, descricao FROM skills")}
            for d in plan["dias"]:
                d["n_revisoes"] = len(d.pop("revisoes"))
                for e in d["entradas"]:
                    e["descricao"] = descr.get(e["skill"], "")
            plan["adiadas"] = len(plan["adiadas"])
            plan.pop("dominio", None)
            return plan

    @app.post("/api/replanejar")
    def replanejar(r: Replan):
        with st.lock:
            replan(st.conn, st.thr, st.today() + timedelta(days=1 if r.amanha else 0))
        return plano()

    @app.post("/api/reiniciar")
    def reiniciar():
        if not st.demo:
            raise HTTPException(403, "só disponível no modo demonstração")
        with st.lock:
            st.open()
        return {"ok": True}

    @app.get("/api/buscar")
    def buscar(q: str = ""):
        with st.lock:
            return search_mod.search(st.conn, q[:300])

    # ----------------------------------------------------------------- provão
    def exam_view_public(exam_id: int) -> dict:
        v = exam_mod.view_exam(st.conn, exam_id, st.now())
        for it in v["itens"]:
            it["imagem"] = image_url(it["imagem"])
        return v

    @app.get("/api/provao/estado")
    def provao_estado():
        with st.lock:
            open_row = exam_mod.open_exam(st.conn)
            years = [r[0] for r in st.conn.execute("SELECT DISTINCT ano FROM items WHERE area='MT' ORDER BY ano")]
            return {"aberto": exam_view_public(open_row["id"]) if open_row else None,
                    "prontidao": exam_mod.readiness(st.conn, st.thr), "historico": exam_mod.history(st.conn),
                    "anos": years, "questoes_montado": st.thr.provao.questoes_montado,
                    "questoes_diagnostico": st.thr.provao.questoes_diagnostico,
                    "minutos_por_questao": st.thr.provao.dia_minutos / st.thr.provao.dia_questoes}

    @app.post("/api/provao/iniciar")
    def provao_iniciar(r: StartExam):
        with st.lock:
            try:
                ex = exam_mod.start_exam(st.conn, st.thr, r.modo, st.now(), year=r.ano)
            except exam_mod.ExamError as e:
                raise HTTPException(400, str(e)) from e
            return {**exam_view_public(ex["id"]), "repetidas": ex.get("repetidas", 0),
                    "distancia_distribuicao": ex.get("distancia_distribuicao")}

    @app.post("/api/provao/marcar")
    def provao_marcar(m: Mark):
        with st.lock:
            row = exam_mod.open_exam(st.conn)
            if row is None:
                raise HTTPException(409, "não há provão em andamento")
            try:
                left = exam_mod.submit(st.conn, row["id"], m.item_id, m.marcada, st.now())
            except exam_mod.ExamError as e:
                raise HTTPException(400, str(e)) from e
            return {"segundos_restantes": left}

    @app.post("/api/provao/encerrar")
    def provao_encerrar():
        with st.lock:
            row = exam_mod.open_exam(st.conn)
            if row is None:
                raise HTTPException(409, "não há provão em andamento")
            report = exam_mod.finish_exam(st.conn, st.thr, row["id"], st.now())
            st.session = StudySession(st.conn, st.thr, today=st.today())   # o motor mudou: recarrega
            st.pending = None
            return report

    @app.get("/api/provao/relatorio/{exam_id}")
    def provao_relatorio(exam_id: int):
        with st.lock:
            try:
                return exam_mod.load_report(st.conn, exam_id)
            except exam_mod.ExamError as e:
                raise HTTPException(404, str(e)) from e

    return app
