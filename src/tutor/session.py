"""Sessão de estudo: liga o motor adaptativo ao banco local.

Persiste o estado do aluno (student_skill, attempts, review_queue e o rating dos itens)
e decide, de forma determinística, o próximo passo: revisão vencida primeiro, depois a
habilidade de menor domínio entre as liberadas. Não acessa a rede.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

from tutor.config import Thresholds
from tutor.engine import elo
from tutor.engine.spaced import SM2, ReviewState, review_quota
from tutor.engine.tutor import AdaptiveTutor
from tutor.generation import explanations_for_feedback
from tutor.knowledge.videos import video_link

LETTERS = "ABCDE"


class StudySession:
    def __init__(self, conn: sqlite3.Connection, thresholds: Thresholds,
                 today: date | None = None) -> None:
        self.conn, self.thr = conn, thresholds
        self.today = today or date.today()
        rev = thresholds.revisao
        self.scheduler = SM2(rev.facilidade_minima, rev.qualidade_acerto, rev.qualidade_erro)
        self._explained: set[str] = set()
        self._practiced: dict[str, int] = {}   # questões novas por habilidade nesta sessão
        self._load()

    # ------------------------------------------------------------ carga
    def _load(self) -> None:
        c = self.conn
        self._key_of: dict[int, str] = {}      # id da habilidade -> chave "MT-H1"
        self._skill_id: dict[str, int] = {}
        items: dict[int, tuple[str, float]] = {}
        self._item_skill: dict[int, str] = {}
        for r in c.execute(
            "SELECT i.id, i.elo_dificuldade, i.nu_param_b, s.id AS sid, s.area, s.codigo"
            " FROM items i JOIN skills s ON s.id = i.skill_id ORDER BY i.id"
        ):
            key = f"{r['area']}-{r['codigo']}"
            self._key_of[r["sid"]] = key
            self._skill_id[key] = r["sid"]
            if r["elo_dificuldade"] is not None:
                rating = r["elo_dificuldade"]
            elif r["nu_param_b"] is not None:
                rating = elo.item_rating_from_irt_b(r["nu_param_b"])
            else:
                rating = self.thr.elo.rating_inicial
            items[r["id"]] = (key, rating)
            self._item_skill[r["id"]] = key
        prereqs: dict[str, list[str]] = {}
        for r in c.execute("SELECT skill_id, prereq_id FROM skill_prereqs"):
            if r["skill_id"] in self._key_of and r["prereq_id"] in self._key_of:
                prereqs.setdefault(self._key_of[r["skill_id"]], []).append(self._key_of[r["prereq_id"]])
        p0, dev = {}, {}
        g_row = c.execute("SELECT valor FROM student_global WHERE chave='elo_geral'").fetchone()
        g = g_row["valor"] if g_row else self.thr.elo.rating_inicial
        legacy = []
        for r in c.execute("SELECT skill_id, p_domina, elo_aluno, desvio_elo FROM student_skill"):
            if r["skill_id"] not in self._key_of:
                continue
            key = self._key_of[r["skill_id"]]
            p0[key] = r["p_domina"]
            if r["desvio_elo"] is not None:
                dev[key] = r["desvio_elo"]
            else:                                  # estado antigo: só havia o rating por habilidade
                dev[key] = r["elo_aluno"] - g
                legacy.append((dev[key], r["skill_id"]))
        if legacy or (g_row is None and p0):       # migra uma vez, para o geral não deslocar os desvios depois
            c.executemany("UPDATE student_skill SET desvio_elo=? WHERE skill_id=?", legacy)
            c.execute("INSERT OR IGNORE INTO student_global (chave, valor) VALUES ('elo_geral', ?)", (g,))
            c.commit()
        seen = {r[0] for r in c.execute("SELECT DISTINCT item_id FROM attempts")}
        self.tutor = AdaptiveTutor(self.thr, items, prereqs, initial_p=p0, seen=seen,
                                   initial_general=g, initial_deviation=dev)

    # --------------------------------------------------------- revisões
    def _review_state(self, item_id: int) -> ReviewState | None:
        r = self.conn.execute("SELECT * FROM review_queue WHERE item_id=?", (item_id,)).fetchone()
        if r is None:
            return None
        return ReviewState(interval=int(r["intervalo"]), ease=r["facilidade"],
                           repetitions=r["repeticoes"], due=date.fromisoformat(r["proxima_revisao"]))

    def _done_today(self, context: str | None = None) -> int:
        sql = "SELECT COUNT(*) FROM attempts WHERE substr(criado_em,1,10)=?"
        args: list = [self.today.isoformat()]
        if context:
            sql += " AND contexto=?"
            args.append(context)
        return self.conn.execute(sql, args).fetchone()[0]

    def review_quota_left(self) -> int:
        """Revisões que ainda cabem hoje (limite diário da agenda, ver D14)."""
        a = self.thr.agenda
        done = self._done_today("revisao")
        total = len(self.due_reviews()) + done           # atraso no início do dia
        quota = review_quota(total, a.questoes_por_dia, a.fracao_revisao, a.fracao_max_revisao, a.dias)
        return max(0, quota - done)

    def progress_today(self) -> dict:
        """Resumo do dia: o que foi feito e a meta."""
        return {"data": self.today.isoformat(), "meta_questoes": self.thr.agenda.questoes_por_dia,
                "revisoes": self._done_today("revisao"), "pratica": self._done_today("sessao"),
                "revisoes_vencidas": len(self.due_reviews()),
                "revisoes_restantes_hoje": self.review_quota_left()}

    def due_reviews(self) -> list[int]:
        rows = self.conn.execute(
            "SELECT item_id FROM review_queue WHERE proxima_revisao <= ?"
            " ORDER BY proxima_revisao, item_id", (self.today.isoformat(),))
        return [r[0] for r in rows]

    # ------------------------------------------------------ metadados
    def _skill_info(self, skill_key: str) -> tuple[dict, dict]:
        r = self.conn.execute(
            "SELECT s.codigo, s.area, s.descricao, src.document, src.locator, src.year,"
            " src.license, src.accessed_at FROM skills s JOIN sources src ON src.id = s.source_id"
            " WHERE s.id=?", (self._skill_id[skill_key],)).fetchone()
        hab = {"codigo": r["codigo"], "area": r["area"], "descricao": r["descricao"]}
        fonte = {"document": r["document"], "locator": r["locator"], "year": r["year"],
                 "license": r["license"], "accessed_at": r["accessed_at"]}
        return hab, fonte

    def videos_for(self, skill_key: str) -> list[dict]:
        """Vídeos curados da habilidade (só link e minutagem). Vazio se o catálogo não tiver."""
        rows = self.conn.execute(
            "SELECT v.titulo, v.url, v.inicio_s, v.fim_s, src.license FROM videos v"
            " JOIN sources src ON src.id = v.source_id WHERE v.skill_id=? ORDER BY v.id",
            (self._skill_id[skill_key],)).fetchall()
        return [{"titulo": r["titulo"], "url": video_link(r["url"], r["inicio_s"]),
                 "inicio_s": r["inicio_s"], "fim_s": r["fim_s"], "licenca": r["license"]} for r in rows]

    def _order(self, skill: str) -> int:
        return self.tutor.skills.index(skill)

    # ------------------------------------------------------ próximo passo
    def _review_step(self, item: int) -> dict:
        skill = self._item_skill[item]
        hab, fonte = self._skill_info(skill)
        return {"tipo": "revisao", "skill": skill, "item_id": item, "habilidade": hab, "fonte": fonte}

    def next_step(self, area: str | None = None, *, areas: frozenset[str] | set[str] | None = None,
                  skills: frozenset[str] | set[str] | None = None, explain: bool = True) -> dict | None:
        """Próximo passo.

        `area` ("LC", "CH", "CN", "MT") ou `areas` (várias) restringem a sessão às áreas escolhidas; sem elas, o motor escolhe entre todas.
        `skills` (chaves como "MT-H3") restringe a poucas habilidades, para a prática de UM assunto: nesse modo não há passo de
        explicação (`explain=False`) e, quando as questões novas do assunto acabam, o aluno revê as que já fez, as erradas primeiro."""
        chosen = set(areas) if areas else ({area} if area else None)

        def mine(skill: str) -> bool:
            if skills is not None and skill not in skills:
                return False
            return chosen is None or skill.split("-")[0] in chosen

        due = [i for i in self.due_reviews() if mine(self._item_skill[i])]
        if due and self.review_quota_left() > 0:
            return self._review_step(due[0])
        candidates = [s for s in self.tutor.available_skills() if mine(s) and self.tutor.next_item(s) is not None]
        if not candidates:
            if due:                                 # sem conteúdo novo para oferecer: vale revisar além da cota do dia
                return self._review_step(due[0])
            return self._repeat_step(mine) if skills is not None else None
        # Prioridade = lacuna de domínio dividida pelo que já foi praticado nesta sessão:
        # reforça o mais fraco sem prender o aluno numa habilidade só.
        skill = max(candidates, key=lambda s: (
            (1.0 - self.tutor.mastery(s)) / (1 + self._practiced.get(s, 0)), -self._order(s)))
        hab, fonte = self._skill_info(skill)
        if explain and self.tutor.next_action(skill) == "explicar" and skill not in self._explained:
            self._explained.add(skill)
            return {"tipo": "explicacao", "skill": skill, "item_id": None,
                    "habilidade": hab, "fonte": fonte, "videos": self.videos_for(skill)}
        return {"tipo": "pratica", "skill": skill, "item_id": self.tutor.next_item(skill),
                "habilidade": hab, "fonte": fonte}

    def _repeat_step(self, mine) -> dict | None:
        """Prática de um assunto sem questões novas: devolve uma já feita (a última tentativa errada vem antes; depois, a mais antiga)."""
        rows = self.conn.execute(
            "SELECT a.item_id, a.skill_id, a.acertou, a.criado_em FROM attempts a"
            " WHERE a.id = (SELECT MAX(b.id) FROM attempts b WHERE b.item_id = a.item_id)").fetchall()
        pool = [r for r in rows if self._key_of.get(r["skill_id"]) and mine(self._key_of[r["skill_id"]])]
        if not pool:
            return None
        pick = min(pool, key=lambda r: (int(r["acertou"]), r["criado_em"], r["item_id"]))
        skill = self._key_of[pick["skill_id"]]
        hab, fonte = self._skill_info(skill)
        return {"tipo": "pratica", "skill": skill, "item_id": pick["item_id"], "habilidade": hab, "fonte": fonte, "repeticao": True}

    # ------------------------------------------------------------- resposta
    def answer(self, item_id: int, marked: str, time_s: float | None = None,
               context: str | None = None) -> dict:
        """Registra uma resposta. `context` marca a origem (padrão: sessão ou revisão); o
        provão passa "provao" e não conta como prática nova da sessão."""
        if marked not in LETTERS:
            raise ValueError(f"alternativa inválida: {marked!r}")
        row = self.conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if row is None:
            raise ValueError(f"questão inexistente: {item_id}")
        correct = marked == row["gabarito"]
        skill = self._item_skill[item_id]
        in_review = self._review_state(item_id)
        if context is None and (in_review is None or item_id not in self.due_reviews()):
            self._practiced[skill] = self._practiced.get(skill, 0) + 1

        self.tutor.answer(item_id, correct)
        c = self.conn
        sid = self._skill_id[skill]
        c.execute(
            "INSERT INTO attempts (item_id, skill_id, marcada, acertou, contexto, tempo_s, criado_em)"
            " VALUES (?,?,?,?,?,?,?)",
            (item_id, sid, marked, int(correct), context or ("revisao" if in_review else "sessao"), time_s,
             datetime.combine(self.today, datetime.now().time()).isoformat(timespec="seconds")))
        c.execute(
            "INSERT INTO student_skill (skill_id, p_domina, elo_aluno, ultima_pratica, desvio_elo) VALUES (?,?,?,?,?)"
            " ON CONFLICT(skill_id) DO UPDATE SET p_domina=excluded.p_domina, elo_aluno=excluded.elo_aluno,"
            " ultima_pratica=excluded.ultima_pratica, desvio_elo=excluded.desvio_elo",
            (sid, self.tutor.p(skill), self.tutor.student_rating(skill), self.today.isoformat(),
             self.tutor.skill_deviation(skill)))
        c.execute("INSERT INTO student_global (chave, valor) VALUES ('elo_geral', ?)"
                  " ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (self.tutor.general_rating(),))
        c.execute("UPDATE items SET elo_dificuldade=? WHERE id=?",
                  (self.tutor.item_rating(item_id), item_id))
        if not correct or in_review is not None:
            state = in_review or ReviewState.new(self.thr.revisao.facilidade_inicial)
            new = self.scheduler.schedule(state, correct, self.today)
            c.execute(
                "INSERT INTO review_queue (item_id, proxima_revisao, intervalo, facilidade, repeticoes)"
                " VALUES (?,?,?,?,?) ON CONFLICT(item_id) DO UPDATE SET"
                " proxima_revisao=excluded.proxima_revisao, intervalo=excluded.intervalo,"
                " facilidade=excluded.facilidade, repeticoes=excluded.repeticoes",
                (item_id, new.due.isoformat(), new.interval, new.ease, new.repetitions))
        c.commit()
        return self._feedback(row, marked, correct, skill)

    @staticmethod
    def _percent(dist: dict[str, int]) -> dict[str, float] | None:
        """Porcentagem de participantes por alternativa (BRANCO = em branco ou dupla marcação)."""
        total = sum(dist.values())
        return {k: round(100.0 * v / total, 1) for k, v in dist.items()} if total else None

    def _feedback(self, row: sqlite3.Row, marked: str, correct: bool, skill: str) -> dict:
        """Feedback nível 1: sem gerar nada. Gabarito, marcada, habilidade e distribuição."""
        hab, fonte = self._skill_info(skill)
        hab["fonte"] = fonte
        dist = {r["alternativa"]: r["n"] for r in self.conn.execute(
            "SELECT alternativa, n FROM item_alt_stats WHERE item_id=? ORDER BY alternativa", (row["id"],))}
        return {"item_id": row["id"], "correta": correct, "marcada": marked,
                "gabarito": row["gabarito"], "habilidade": hab, "imagem": row["imagem_path"],
                "distribuicao": dist or None, "distribuicao_pct": self._percent(dist),
                "taxa_acerto_nacional": row["taxa_acerto_inep"], "dominio": self.tutor.mastery(skill),
                "videos": [] if correct else self.videos_for(skill),
                "explicacoes": explanations_for_feedback(self.conn, row["id"], marked, row["gabarito"])}
