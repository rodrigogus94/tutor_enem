"""API e interface web local do tutor.

Um aluno por instância (uso local). Nada sai da máquina: não há chamada de rede, e a
página não carrega fonte, script ou imagem de terceiros. Com `demo=True` o banco é
copiado para a memória, recebe um perfil de exemplo e nada é gravado em disco.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tutor import db
from tutor.agenda import build_plan, replan
from tutor.config import load_thresholds
from tutor import exam as exam_mod
from tutor import essay as essay_mod
from tutor import search as search_mod
from tutor.demo import seed_demo_profile
from tutor.engine import policy
from tutor.generation import usable_text
from tutor.providers import ConsentRequired, ProviderError, build_provider, load_provider_configs
from tutor.session import StudySession

STATIC = Path(__file__).resolve().parent / "static"
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]"})
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# Sem script em linha: só os arquivos do próprio app. Estilo em linha é tolerado (atributos style gerados pela página).
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def allowed_hosts_from_env() -> frozenset[str]:
    """Hosts aceitos no cabeçalho Host. Padrão: só a própria máquina. Para hospedar a demo, defina
    TUTOR_ALLOWED_HOSTS com o endereço público (ex.: meu-app.onrender.com), ou `*` para desligar a checagem."""
    extra = {h.strip().lower() for h in os.environ.get("TUTOR_ALLOWED_HOSTS", "").split(",") if h.strip()}
    return frozenset(LOCAL_HOSTS | extra)


def _host_name(host_header: str) -> str:
    host_header = host_header.strip().lower()
    return host_header[:host_header.index("]") + 1] if host_header.startswith("[") else host_header.split(":")[0]
ROOT = Path(__file__).resolve().parents[3]


class Answer(BaseModel):
    item_id: int
    marcada: str
    tempo_s: float | None = None


class Replan(BaseModel):
    amanha: bool = False


AREAS = {  # código do banco -> (nome, nome curto, slug do site de estudos)
    "LC": ("Linguagens, Códigos e suas Tecnologias", "Linguagens", "linguagens"),
    "CH": ("Ciências Humanas e suas Tecnologias", "Ciências Humanas", "humanas"),
    "CN": ("Ciências da Natureza e suas Tecnologias", "Ciências da Natureza", "natureza"),
    "MT": ("Matemática e suas Tecnologias", "Matemática", "matematica"),
}


def csv_values(raw: list[str] | None) -> list[str]:
    """Aceita `?areas=MT&areas=CN` e `?areas=MT,CN`: devolve a lista sem vazios e sem repetidos, na ordem."""
    out: list[str] = []
    for part in raw or []:
        for v in str(part).split(","):
            v = v.strip()
            if v and v not in out:
                out.append(v)
    return out


def valid_area(area: str | None) -> str | None:
    if area in (None, "", "todas"):
        return None
    if area not in AREAS:
        raise HTTPException(400, "área inválida")
    return area


class StartExam(BaseModel):
    modo: str
    ano: int | None = None
    area: str = "MT"


class EssayIn(BaseModel):
    texto: str
    motivadores: str = ""


class EssaySelf(EssayIn):
    niveis: dict[str, int]
    situacoes_zero: list[int] = []
    tangencia: bool = False


class EssayAI(EssayIn):
    consentimento: bool = False


class ExplainIn(BaseModel):
    item_id: int
    marcada: str = Field(pattern="^[A-E]$")
    consentimento: bool = False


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
               today: date | None = None, essay_provider_factory=None, no_images: bool | None = None,
               ai_orchestrator=None) -> FastAPI:
    data = Path(data_dir) if data_dir else ROOT / "data"
    st = _State(Path(db_path) if db_path else data / "db" / "tutor.db",
                Path(config_path) if config_path else ROOT / "config" / "limiares.yaml", demo, today)
    app = FastAPI(title="Tutor Enem", docs_url=None, redoc_url=None, openapi_url=None)
    allowed = allowed_hosts_from_env()

    @app.middleware("http")
    async def security(request, call_next):
        """Serviço local: aceita só a própria máquina (contra DNS rebinding), recusa envio vindo de outro
        site (contra CSRF, já que há rotas POST sem corpo) e fecha os cabeçalhos de segurança."""
        host = request.headers.get("host", "")
        if "*" not in allowed and _host_name(host) not in allowed:
            return PlainTextResponse("Host não permitido.", status_code=400)
        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("origin")
            fetch_site = request.headers.get("sec-fetch-site")
            if (origin is not None and origin.split("://", 1)[-1] != host) or fetch_site not in (None, "same-origin", "none"):
                return PlainTextResponse("Origem não permitida.", status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"          # dados do aluno não ficam em cache
        return response

    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")
    criteria = essay_mod.load_criteria(ROOT / "config" / "redacao_criterios.yaml")
    guidance = essay_mod.load_guidance(ROOT / "config" / "redacao_orientacoes.yaml")

    def default_factory():
        name = os.environ.get("TUTOR_ESSAY_PROVIDER", "")
        if not name:
            raise ProviderError("nenhum provedor escolhido: defina TUTOR_ESSAY_PROVIDER (ver README)")
        cfgs = load_provider_configs(ROOT / "config" / "provedores.yaml")
        if name not in cfgs:
            raise ProviderError(f"provedor desconhecido: {name}")
        return build_provider(cfgs[name])

    make_provider = essay_provider_factory or default_factory
    if no_images is None:
        no_images = os.environ.get("DEMO_NO_IMAGES", "").lower() in ("1", "true", "sim")
    st.no_images = no_images
    images = data / "images"
    if images.is_dir() and not no_images:           # sem imagens de questões, a rota nem existe (D27)
        app.mount("/imagens", StaticFiles(directory=str(images)), name="imagens")

    def image_url(path: str | None) -> str | None:
        return "/imagens/" + Path(path).name if path and not no_images else None

    exam_links: dict[int, str | None] = {}

    def exam_link(year: int) -> str | None:
        """Endereço da prova original no site do Inep (a fonte registrada na importação)."""
        if year not in exam_links:
            row = st.conn.execute("SELECT locator FROM sources WHERE document LIKE ? AND locator LIKE 'https://%' LIMIT 1",
                                  (f"Enem {year}, prova impressa%",)).fetchone()
            exam_links[year] = row["locator"] if row else None
        return exam_links[year]

    def public_step(step: dict) -> dict:
        out = {k: step[k] for k in ("tipo", "skill", "habilidade", "fonte")}
        if step.get("repeticao"):
            out["repeticao"] = True
        if step["tipo"] == "explicacao":
            out["videos"] = step.get("videos", [])
        else:
            r = st.conn.execute("SELECT id, area, ano, numero_questao, imagem_path FROM items WHERE id=?",
                                (step["item_id"],)).fetchone()
            out["item"] = {"id": r["id"], "area": r["area"], "ano": r["ano"], "numero": r["numero_questao"],
                           "imagem": image_url(r["imagem_path"]), "link_prova": exam_link(r["ano"])}   # sem gabarito
        return out

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/hoje")
    def hoje():
        with st.lock:
            s = st.fresh()
            return {**s.progress_today(), "demo": st.demo, "sem_imagens": no_images,
                    "habilidades_dominadas": sum(
                        1 for k in s.tutor.skills if s.tutor.mastery(k) >= st.thr.politica.limiar_dominio),
                    "habilidades": len(s.tutor.skills)}

    @app.get("/api/areas")
    def areas():
        """As quatro áreas com questões importadas, para o seletor da interface."""
        with st.lock:
            out = []
            for code, (nome, curto, slug) in AREAS.items():
                n = st.conn.execute("SELECT COUNT(*) FROM items WHERE area=?", (code,)).fetchone()[0]
                if n == 0:
                    continue
                years = [r[0] for r in st.conn.execute("SELECT DISTINCT ano FROM items WHERE area=? ORDER BY ano", (code,))]
                out.append({"codigo": code, "nome": nome, "curto": curto, "questoes": n, "anos": years,
                            "habilidades": st.conn.execute("SELECT COUNT(*) FROM skills WHERE area=?", (code,)).fetchone()[0]})
            return {"areas": out, "site_url": os.environ.get("TUTOR_SITE_URL", "").strip() or None}

    @app.get("/api/proximo")
    def proximo(area: str | None = None, areas: list[str] | None = Query(None), habilidades: list[str] | None = Query(None)):
        """Próximo passo. `area` (uma) ou `areas` (várias, "MT,CN") escolhem as áreas; `habilidades` ("MT-H3,MT-H4") fixa a prática
        num assunto (sem passo de explicação; quando acabam as questões novas, o aluno revê as que já fez)."""
        chosen = {valid_area(a) for a in csv_values(areas)} - {None}
        if not chosen and valid_area(area):
            chosen = {valid_area(area)}
        wanted = csv_values(habilidades)
        with st.lock:
            s = st.fresh()
            focus = None
            if wanted:
                focus = {k for k in wanted if k in s.tutor.skills and (not chosen or k.split("-")[0] in chosen)}
                if not focus:
                    return {"tipo": "fim", "motivo": "sem_habilidades"}

            def fits(step: dict) -> bool:
                skill = str(step.get("skill", ""))
                return ((not chosen or skill.split("-")[0] in chosen) and (focus is None or (skill in focus and step["tipo"] != "explicacao")))

            if st.pending is not None and not fits(st.pending):
                st.pending = None                      # trocou de área ou de assunto: o passo em aberto era de outro
            if st.pending is None:
                step = s.next_step(areas=chosen or None, skills=focus, explain=focus is None)
                if step is None:
                    return {"tipo": "fim", "motivo": "sem_questoes"}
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
            row = st.conn.execute("SELECT ano FROM items WHERE id=?", (a.item_id,)).fetchone()
            fb["link_prova"] = exam_link(row["ano"])
            if no_images:                      # explicações geradas derivam do texto da questão
                fb["explicacoes"] = None
            return fb

    @app.get("/api/dominio")
    def dominio():
        with st.lock:
            s = st.fresh()
            rows = st.conn.execute("SELECT area, codigo, competencia, descricao FROM skills ORDER BY id").fetchall()
            return [{"skill": f"{r['area']}-{r['codigo']}", "area": r["area"], "competencia": r["competencia"], "codigo": r["codigo"], "descricao": r["descricao"],
                     "dominio": round(s.tutor.mastery(f"{r['area']}-{r['codigo']}"), 3),
                     "estagio": policy.stage(s.tutor.mastery(f"{r['area']}-{r['codigo']}"), st.thr.politica)}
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

    # ------------------------------------------------------- IA: explicar o erro (D37)
    ai_holder = {"orch": ai_orchestrator}

    def ai_on() -> bool:
        """Desligada por padrão (o app é offline). Liga com TUTOR_ENABLE_AI=1 e nunca na demonstração pública."""
        if ai_orchestrator is not None:
            return True
        return not st.demo and os.environ.get("TUTOR_ENABLE_AI", "").lower() in ("1", "true", "sim")

    def ai_get():
        if ai_holder["orch"] is None:
            from tutor.ai.orchestrator import AIConfig, build_orchestrator
            from tutor.ai.service import make_provider_factory
            cfg = AIConfig.load(ROOT / "config" / "ai.yaml")
            skills = {r["codigo"]: r["descricao"] for r in st.conn.execute("SELECT codigo, descricao FROM skills WHERE area='MT'")}   # só os assuntos de Matemática do site citam habilidades
            ai_holder["orch"] = build_orchestrator(ROOT, cfg=cfg, provider_factory=make_provider_factory(ROOT, cfg), skills_text=skills)
        return ai_holder["orch"]

    @app.get("/api/ia/estado")
    def ia_estado():
        if not ai_on():
            return {"ativo": False}
        prov = ai_get().state()["provedor"]
        return {"ativo": True, "provedor": prov["nome"], "pronto": prov["pronto"], "modelo": prov.get("modelo")}

    @app.post("/api/ia/explicar")
    def ia_explicar(a: ExplainIn):
        if not ai_on():
            raise HTTPException(403, "a IA está desligada (defina TUTOR_ENABLE_AI=1)")
        with st.lock:
            row = st.conn.execute("SELECT i.*, s.codigo, s.descricao AS hab FROM items i JOIN skills s ON s.id=i.skill_id WHERE i.id=?",
                                  (a.item_id,)).fetchone()
            if row is None:
                raise HTTPException(404, "questão inexistente")
            if not st.conn.execute("SELECT 1 FROM attempts WHERE item_id=? AND marcada=?", (a.item_id, a.marcada)).fetchone():
                raise HTTPException(409, "você ainda não respondeu esta questão com essa alternativa")
            alts = json.loads(row["alternativas"])
            why = usable_text(row["enunciado"], alts)
            if why:
                raise HTTPException(400, f"Não dá para explicar esta questão por texto: {why}.")
            dist = {r["alternativa"]: r["n"] for r in st.conn.execute("SELECT alternativa, n FROM item_alt_stats WHERE item_id=?", (a.item_id,))}
            pct = StudySession._percent(dist)
            args = dict(item_id=row["id"], statement=row["enunciado"], alternatives=alts, correct=row["gabarito"], marked=a.marcada,
                        skill_code=row["codigo"], skill_text=row["hab"], distribution=pct, consent=a.consentimento,
                        area=AREAS[row["area"]][2])
        out = ai_get().explain_error(**args)
        if out.get("tipo") == "erro":
            raise HTTPException(400, out["erro"])
        return out

    @app.get("/api/buscar")
    def buscar(q: str = ""):
        with st.lock:
            return search_mod.search(st.conn, q[:300], include_questions=not no_images)

    # ---------------------------------------------------------------- redação
    def essay_guard(texto: str) -> None:
        if len(texto) > 20000:
            raise HTTPException(400, "texto longo demais (limite de 20.000 caracteres)")

    @app.get("/api/redacao/criterios")
    def redacao_criterios():
        return {**essay_mod.criteria_view(criteria), "orientacoes": essay_mod.guidance_view(guidance)}

    @app.post("/api/redacao/analisar")
    def redacao_analisar(e: EssayIn):
        essay_guard(e.texto + e.motivadores)
        try:
            return essay_mod.analyze(e.texto, e.motivadores, st.thr.redacao)
        except essay_mod.EssayError as ex:
            raise HTTPException(400, str(ex)) from ex

    @app.post("/api/redacao/autoavaliar")
    def redacao_autoavaliar(e: EssaySelf):
        essay_guard(e.texto + e.motivadores)
        try:
            result = essay_mod.self_assess(e.niveis, e.situacoes_zero, e.tangencia)
            analysis = essay_mod.analyze(e.texto, e.motivadores, st.thr.redacao) if e.texto.strip() else None
        except essay_mod.EssayError as ex:
            raise HTTPException(400, str(ex)) from ex
        if not st.demo and e.texto.strip():          # no modo demonstração nada é gravado
            with st.lock:
                essay_mod.save_essay(st.conn, e.texto, st.now(), lines=analysis["linhas_total"],
                                     copy_detected=analysis["linhas_com_copia"] > 0, self_assessment=result)
        return {**result, "salvo": bool(not st.demo and e.texto.strip())}

    @app.get("/api/redacao/ia/estado")
    def redacao_ia_estado():
        if st.demo:
            return {"disponivel": False, "motivo": "A correção por IA fica desligada no modo demonstração."}
        try:
            prov = make_provider()
        except ProviderError as ex:
            return {"disponivel": False, "motivo": str(ex)}
        with st.lock:
            validated = essay_mod.provider_validated(st.conn, prov.nome)
        return {"disponivel": True, "provedor": f"{prov.nome}:{prov.modelo}", "tipo": prov.tipo, "validado": validated,
                "envia_texto_para_fora": prov.tipo == "api", "aviso": essay_mod.WARNING}

    @app.post("/api/redacao/ia")
    def redacao_ia(e: EssayAI):
        if st.demo:
            raise HTTPException(403, "a correção por IA fica desligada no modo demonstração")
        essay_guard(e.texto + e.motivadores)
        try:
            prov = make_provider()
        except ProviderError as ex:
            raise HTTPException(503, str(ex)) from ex
        try:
            with st.lock:
                out = essay_mod.ai_review(st.conn, prov, criteria, e.texto, e.motivadores, st.thr.redacao,
                                          consent=e.consentimento, guidance=guidance)
                analysis = essay_mod.analyze(e.texto, e.motivadores, st.thr.redacao)
                essay_mod.save_essay(st.conn, e.texto, st.now(), lines=analysis["linhas_total"],
                                     copy_detected=analysis["linhas_com_copia"] > 0, ai=out)
        except ConsentRequired as ex:
            raise HTTPException(403, str(ex)) from ex
        except essay_mod.EssayError as ex:
            raise HTTPException(422, f"a resposta do modelo não pôde ser usada: {ex}") from ex
        except ProviderError as ex:
            raise HTTPException(502, str(ex)) from ex
        out["analise"] = analysis
        return out

    # ----------------------------------------------------------------- provão
    def exam_view_public(exam_id: int) -> dict:
        v = exam_mod.view_exam(st.conn, exam_id, st.now())
        for it in v["itens"]:
            it["imagem"] = image_url(it["imagem"])
            it["link_prova"] = exam_link(it["ano"])
        return v

    @app.get("/api/provao/estado")
    def provao_estado(area: str = "MT"):
        area = valid_area(area) or "MT"
        with st.lock:
            open_row = exam_mod.open_exam(st.conn)
            years = [r[0] for r in st.conn.execute("SELECT DISTINCT ano FROM items WHERE area=? ORDER BY ano", (area,))]
            return {"aberto": exam_view_public(open_row["id"]) if open_row else None, "area": area,
                    "prontidao": exam_mod.readiness(st.conn, st.thr, area), "historico": exam_mod.history(st.conn),
                    "anos": years, "questoes_montado": st.thr.provao.questoes_montado,
                    "questoes_diagnostico": st.thr.provao.questoes_diagnostico,
                    "minutos_por_questao": st.thr.provao.dia_minutos / st.thr.provao.dia_questoes}

    @app.post("/api/provao/iniciar")
    def provao_iniciar(r: StartExam):
        with st.lock:
            try:
                ex = exam_mod.start_exam(st.conn, st.thr, r.modo, st.now(), year=r.ano, area=valid_area(r.area) or "MT")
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
