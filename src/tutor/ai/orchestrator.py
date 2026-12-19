"""Orquestrador de IA: decide, a cada pergunta, quem responde e de onde vem a resposta.

Papéis (D37; reabre a D20 e a regra de "nada em tempo real" do plano original, com cache e rótulo):
  1. Roteador (IA leve, CPU): descobre a área e o assunto do texto, ou usa o assunto da página em que o aluno está.
  2. Especialista do assunto: RAG (FTS5 + TF-IDF + RRF) sobre a base do assunto, prompt próprio e o modelo de linguagem.
  3. Respostas salvas (um banco por área): pergunta igual ou muito parecida, com os mesmos números, volta do banco.
  4. Provedor de linguagem: DeepSeek por padrão (chave só no ambiente), qualquer outro da interface única, ou a conta que o
     aluno conectou. Sem consentimento, sem rede, sem chave ou com o orçamento do dia estourado: só trechos das fontes.
Quem decide é o código; o modelo só redige a resposta a partir dos trechos recuperados e é obrigado a citá-los.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yaml

from tutor.ai import planner as pl
from tutor.ai import specialist as sp
from tutor.ai.corpus import AREA_NAMES, Corpus, Topic
from tutor.ai.guardrails import guard_output, sanitize_history, scan_input, strip_hidden
from tutor.ai.router import Route, Router
from tutor.ai.rules import Rules
from tutor.ai.scope import Scope
from tutor.ai.store import AreaStore, Retrieval
from tutor.ai.textutil import query_words
from tutor.providers import Provider, ProviderError

log = logging.getLogger("tutor.ai.seguranca")
DEFAULT_RULES = Path(__file__).resolve().parents[3] / "config" / "ai_regras.yaml"

LABEL_CACHED = "Resposta salva (já gerada antes para uma pergunta igual ou parecida)"
LABEL_SOURCES = "Trechos das fontes do projeto (sem IA)"
LABEL_REFUSE = "Sem base nas fontes"
LABEL_SCOPE = "Fora do escopo: só respondo dúvidas de estudo dos assuntos do site"
LABEL_BLOCKED = "Pedido bloqueado pela segurança"


def label_generated(model: str) -> str:
    """O aluno não precisa saber qual modelo respondeu (o nome do modelo vai só no campo `modelo`, para o registro interno)."""
    return "Gerada por inteligência artificial, não revisada por um professor. Para dúvidas aprofundadas, procure um professor."


@dataclass(frozen=True)
class AIConfig:
    default_provider: str = "deepseek"
    own_account_provider: str = "openrouter"
    prices: dict = field(default_factory=dict)
    k: int = 4
    min_coverage: float = 0.40
    min_cosine: float = 0.08
    router_min_confidence: float = 0.12
    router_min_margin: float = 0.015
    scope_min_score: float = 0.06
    semantic_threshold: float = 0.90
    max_question_chars: int = 600
    max_tokens_doubt: int = 700
    max_tokens_error: int = 800
    daily_budget_usd: float = 2.0
    embeddings_model: str = ""
    embeddings_url: str = ""

    @classmethod
    def load(cls, path: str | Path) -> "AIConfig":
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        rec, rot, cache, ger = d.get("recuperacao", {}), d.get("roteador", {}), d.get("cache", {}), d.get("geracao", {})
        emb = d.get("embeddings", {})
        return cls(
            default_provider=d.get("provedor_padrao", "deepseek"), own_account_provider=d.get("provedor_conta_propria", "openrouter"),
            prices=d.get("precos", {}), k=int(rec.get("trechos", 4)), min_coverage=float(rec.get("cobertura_minima", 0.4)),
            min_cosine=float(rec.get("cosseno_minimo", 0.08)), router_min_confidence=float(rot.get("confianca_minima", 0.12)),
            router_min_margin=float(rot.get("margem_minima", 0.015)),
            scope_min_score=float(d.get("escopo", {}).get("pontuacao_minima_roteador", 0.06)), semantic_threshold=float(cache.get("limiar_semantico", 0.9)),
            max_question_chars=int(ger.get("pergunta_max_chars", 600)), max_tokens_doubt=int(ger.get("max_tokens_duvida", 700)),
            max_tokens_error=int(ger.get("max_tokens_erro", 800)),
            daily_budget_usd=float(d.get("orcamento", {}).get("diario_usd", 2.0)),
            embeddings_model=str(emb.get("modelo") or ""), embeddings_url=str(emb.get("url") or ""))


# provider_factory(user_key) -> Provider. Com `user_key`, devolve o provedor da conta própria do aluno.
ProviderFactory = Callable[[str | None], Provider]


class Orchestrator:
    def __init__(self, corpus: Corpus, stores: dict[str, AreaStore], router: Router, cfg: AIConfig,
                 provider_factory: ProviderFactory | None = None, rules: Rules | None = None) -> None:
        self.corpus, self.stores, self.router, self.cfg = corpus, stores, router, cfg
        self._factory = provider_factory
        self._default: Provider | None = None
        self.rules = rules or Rules.load(DEFAULT_RULES)          # regras de segurança e de escopo (D39), em config/ai_regras.yaml
        self.scope = Scope(self.rules)
        self.events: Counter[str] = Counter()                    # contadores de segurança: nunca guardam o texto do aluno

    def _event(self, name: str, **info) -> None:
        self.events[name] += 1
        if info:
            log.warning("%s %s", name, " ".join(f"{k}={v}" for k, v in info.items()))

    # ---------------------------------------------------------------- apoio
    def _topic_info(self, area: str, slug: str) -> Topic | None:
        return self.corpus.topic(area, slug)

    def _provider(self, user_key: str | None) -> Provider:
        if self._factory is None:
            raise ProviderError("nenhum provedor configurado")
        if user_key:
            return self._factory(user_key)
        if self._default is None:
            self._default = self._factory(None)
        return self._default

    def cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        p = self.cfg.prices.get(model)
        if not p:
            return 0.0
        return round((tokens_in * p["entrada"] + tokens_out * p["saida"]) / 1_000_000, 6)

    def spent_today(self) -> float:
        return sum(s.usage_today()["custo_usd"] for s in self.stores.values())

    def over_budget(self) -> bool:
        return self.cfg.daily_budget_usd > 0 and self.spent_today() >= self.cfg.daily_budget_usd

    def state(self) -> dict:
        try:
            prov = self._provider(None)
            provider = {"nome": prov.nome, "modelo": prov.modelo, "pronto": True}
        except Exception as e:                      # sem chave / desligado: o chat segue em modo "só trechos"
            provider = {"nome": self.cfg.default_provider, "modelo": None, "pronto": False, "motivo": str(e)}
        return {"provedor": provider, "gasto_hoje_usd": round(self.spent_today(), 6), "orcamento_diario_usd": self.cfg.daily_budget_usd,
                "areas": {a: s.stats() for a, s in self.stores.items()}, "corpus_versao": self.corpus.version,
                "seguranca": dict(self.events)}

    def route(self, text: str, area: str | None = None, topic: str | None = None) -> tuple[str, str, Route | None]:
        """(área, assunto, rota). Se o aluno já está num assunto, vale o que ele informou."""
        if area and topic and self._topic_info(area, topic):
            return area, topic, None
        r = self.router.route(text)
        return r.area, r.topic, r

    # ---------------------------------------------------------------- dúvida
    def ask(self, question: str, *, area: str | None = None, topic: str | None = None, consent: bool = False,
            user_key: str | None = None, history: list[dict] | None = None) -> dict:
        question = re.sub(r"\s+", " ", strip_hidden(question or "")).strip()
        if len(question) < 3:
            return {"tipo": "erro", "erro": "Escreva a sua dúvida com algumas palavras."}
        if len(question) > self.cfg.max_question_chars:
            return {"tipo": "erro", "erro": f"A pergunta pode ter até {self.cfg.max_question_chars} caracteres."}
        here = self._topic_info(area, topic) if area and topic else None
        here_name = here.name if here else None
        # 1) guardrails de entrada: tentativa de injeção de prompt é barrada antes de qualquer outra coisa (e nunca chega ao modelo)
        verdict = scan_input(question, self.rules)
        if verdict.blocked:
            self._event("entrada_bloqueada", categorias=",".join(verdict.categories), padroes=",".join(verdict.ids), pontos=verdict.score)
            return {"tipo": "bloqueada", "origem": "bloqueada", "rotulo": LABEL_BLOCKED,
                    "resposta": self.rules.guard_messages.get("bloqueada", "").replace("{assunto}", here_name or "o assunto que você está estudando")}
        history = sanitize_history(history, self.rules)
        # 2) escopo: só estudo dos assuntos do site
        if self.scope.is_greeting(question):
            self._event("saudacao")
            return {"tipo": "saudacao", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": self.scope.message("saudacao", here_name)}
        task = self.scope.task(question)
        if task:
            self._event("fora_do_escopo_tarefa", tipo=task)
            return {"tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": self.scope.message(task, here_name)}
        if not query_words(question):
            return {"tipo": "erro", "erro": "Diga qual é a dúvida, com algumas palavras do conteúdo (por exemplo: \"O que é tema?\")."}
        a, t, route = self.route(question, area, topic)
        if route is not None and (route.score < self.cfg.router_min_confidence or route.margin < self.cfg.router_min_margin):
            if route.score < self.cfg.scope_min_score:
                self._event("fora_do_escopo_assunto")
                return {"tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": self.scope.message("fora_do_escopo", None)}
            options = [{"area": x, "assunto": y, "nome": self._topic_info(x, y).name} for x, y, _ in route.ranking]
            return {"tipo": "esclarecer", "resposta": "Não tenho certeza de qual assunto é a sua dúvida. Sobre qual deles você quer falar?",
                    "opcoes": options, "roteador": {"score": route.score, "margem": route.margin}}
        info = self._topic_info(a, t)
        store = self.stores[a]
        base = {"assunto": {"area": a, "area_nome": AREA_NAMES.get(a, a), "slug": t, "nome": info.name},
                "roteador": ({"score": route.score, "margem": route.margin} if route else None)}
        use_cache = not history
        if use_cache:
            found = store.find_answer(t, "duvida", question, self.corpus.version, sp.PROMPT_VERSION, self.cfg.semantic_threshold)
            if found:
                row, sim = found
                store.touch_answer(row["id"])
                return {**base, "tipo": "resposta", "id": row["id"], "resposta": row["resposta"], "fontes": _loads(row["fontes"]),
                        "origem": "salva", "rotulo": LABEL_CACHED, "modelo": row["modelo"], "similaridade": sim,
                        "tokens_in": 0, "tokens_out": 0, "custo_usd": 0.0}
        ret = store.retrieve(question, t, self.cfg.k)
        if not self._enough(ret):
            if self.router.rank(question)[0][2] < self.cfg.scope_min_score:        # nenhum assunto do site se parece com a pergunta
                self._event("fora_do_escopo_assunto")
                return {**base, "tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE,
                        "resposta": self.scope.message("fora_do_escopo", info.name)}
            return {**base, "tipo": "recusa", "origem": "recusa", "rotulo": LABEL_REFUSE,
                    "resposta": f"Não encontrei base nas fontes de «{info.name}» para responder essa pergunta com segurança. "
                                "Reveja a aula e o texto de apoio deste assunto ou reformule a dúvida com as palavras do conteúdo.",
                    "fontes": sp.sources_view(ret.hits[:2]), "cobertura": ret.coverage}
        sources = sp.sources_view(ret.hits)
        if not consent:
            return {**base, "tipo": "resposta", "origem": "trechos", "rotulo": LABEL_SOURCES, "precisa_consentimento": True,
                    "resposta": sp.fallback_text(ret.hits, "Para gerar uma resposta com IA preciso do seu consentimento para enviar a sua pergunta ao provedor."),
                    "fontes": sources}
        if self.over_budget():
            return self._fallback(base, ret, sources, "O limite de uso da IA de hoje foi atingido; volte amanhã.")
        nonce = sp.new_nonce()
        system = sp.system_for("duvida", info.name, AREA_NAMES.get(a, a), nonce)
        try:
            prov = self._provider(user_key)
            gen = prov.generate_with_usage(sp.doubt_prompt(question, ret.hits, history, nonce), system=system,
                                           max_tokens=self.cfg.max_tokens_doubt, student_text=True, consent=True)
        except ProviderError as e:
            return self._fallback(base, ret, sources, f"A IA não está disponível agora ({_short(e)}).")
        cost = self.cost(prov.modelo, gen.tokens_in, gen.tokens_out)
        store.record_usage(prov.nome, prov.modelo, gen.tokens_in, gen.tokens_out, cost)
        if self.rules.scope_token in (gen.text or ""):          # o próprio modelo disse que a pergunta foge do escopo (ou era uma tentativa de desvio)
            self._event("fora_do_escopo_modelo")
            return {**base, "tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE,
                    "resposta": self.scope.message("fora_do_escopo", info.name), "tokens_in": gen.tokens_in, "tokens_out": gen.tokens_out, "custo_usd": cost}
        out = guard_output(gen.text, self.rules, secrets=[system], canary=sp.CANARY, n_sources=len(ret.hits), need_citation=True)
        if not out.ok:                                          # saída suspeita: não chega ao aluno, volta para os trechos das fontes
            self._event("saida_barrada", motivo="; ".join(out.reasons))
            return self._fallback(base, ret, sources, self.rules.guard_messages.get("resposta_barrada", "Não consegui montar uma resposta segura."))
        if out.changes:
            self._event("saida_limpa", ajuste="; ".join(out.changes))
        text = out.text
        rid = None
        if use_cache and not user_key:
            rid = store.save_answer(topic=t, kind="duvida", question=question, answer=text, sources=sources, model=prov.modelo,
                                    provider=prov.nome, corpus_version=self.corpus.version, prompt_version=sp.PROMPT_VERSION,
                                    tokens_in=gen.tokens_in, tokens_out=gen.tokens_out, cost_usd=cost)
        return {**base, "tipo": "resposta", "id": rid, "resposta": text, "fontes": sources, "citadas": sp.cited(text),
                "origem": "gerada", "rotulo": label_generated(prov.modelo), "modelo": prov.modelo,
                "tokens_in": gen.tokens_in, "tokens_out": gen.tokens_out, "custo_usd": cost}

    # ----------------------------------------------------------- erro de questão
    def explain_error(self, *, item_id: int, statement: str, alternatives: dict[str, str], correct: str, marked: str,
                      skill_code: str, skill_text: str, distribution: dict[str, float] | None = None,
                      consent: bool = False, user_key: str | None = None, area: str = "matematica") -> dict:
        """Feedback detalhado de uma questão errada. A mesma questão com a mesma alternativa marcada nunca chama a API duas vezes."""
        if marked == correct:
            return {"tipo": "erro", "erro": "Você acertou esta questão."}
        if len(statement.strip()) < 30:
            return {"tipo": "erro", "erro": "Este banco não tem o texto da questão (só a imagem), então não dá para gerar a explicação."}
        cands = [t for t in self.corpus.topics_by_skill(skill_code) if t.area == area] or [t for t in self.corpus.topics if t.area == area]
        ranking = [r for r in self.router.rank(statement + " " + skill_text) if any(r[0] == c.area and r[1] == c.slug for c in cands)]
        a, t = (ranking[0][0], ranking[0][1]) if ranking else (cands[0].area, cands[0].slug)
        info = self._topic_info(a, t)
        store = self.stores[a]
        base = {"assunto": {"area": a, "area_nome": AREA_NAMES.get(a, a), "slug": t, "nome": info.name}}
        key_text = f"item{item_id} marcada{marked}"
        found = store.find_answer(t, "erro", key_text, self.corpus.version, sp.PROMPT_VERSION, None)
        if found:
            row, _ = found
            store.touch_answer(row["id"])
            return {**base, "tipo": "resposta", "id": row["id"], "resposta": row["resposta"], "fontes": _loads(row["fontes"]),
                    "origem": "salva", "rotulo": LABEL_CACHED, "modelo": row["modelo"], "tokens_in": 0, "tokens_out": 0, "custo_usd": 0.0}
        ret = store.retrieve(skill_text + " " + statement[:300], t, self.cfg.k)
        sources = sp.sources_view(ret.hits)
        if not consent:
            return {**base, "tipo": "resposta", "origem": "trechos", "rotulo": LABEL_SOURCES, "precisa_consentimento": True,
                    "resposta": sp.fallback_text(ret.hits, "Para explicar o seu erro com IA preciso do seu consentimento para enviar o enunciado ao provedor."),
                    "fontes": sources}
        if self.over_budget():
            return self._fallback(base, ret, sources, "O limite de uso da IA de hoje foi atingido; volte amanhã.")
        try:
            prov = self._provider(user_key)
            prompt = sp.error_prompt(statement=statement, alternatives=alternatives, correct=correct, marked=marked,
                                     skill=f"{skill_code}: {skill_text}", distribution=distribution, hits=ret.hits)
            system = sp.system_for("erro", info.name, AREA_NAMES.get(a, a))
            gen = prov.generate_with_usage(prompt, system=system, max_tokens=self.cfg.max_tokens_error, student_text=True, consent=True)
        except ProviderError as e:
            return self._fallback(base, ret, sources, f"A IA não está disponível agora ({_short(e)}).")
        out = guard_output(gen.text, self.rules, secrets=[system], canary=sp.CANARY, n_sources=len(ret.hits), need_citation=False)
        if not out.ok:
            self._event("saida_barrada", motivo="; ".join(out.reasons))
        elif out.changes:
            self._event("saida_limpa", ajuste="; ".join(out.changes))
        text = out.text
        cost = self.cost(prov.modelo, gen.tokens_in, gen.tokens_out)
        store.record_usage(prov.nome, prov.modelo, gen.tokens_in, gen.tokens_out, cost)
        problems = sp.check_error_explanation(text, correct)
        if not text or problems:                     # a verificação contra o gabarito vale mais que o texto bonito
            return {**base, "tipo": "recusa", "origem": "recusa", "rotulo": LABEL_REFUSE, "fontes": sources,
                    "resposta": "Não consegui gerar uma explicação que bata com o gabarito oficial. Veja o texto de apoio do assunto e a explicação da habilidade.",
                    "problemas": problems}
        rid = None
        if not user_key:
            rid = store.save_answer(topic=t, kind="erro", question=key_text, answer=text, sources=sources, model=prov.modelo,
                                    provider=prov.nome, corpus_version=self.corpus.version, prompt_version=sp.PROMPT_VERSION,
                                    tokens_in=gen.tokens_in, tokens_out=gen.tokens_out, cost_usd=cost)
        return {**base, "tipo": "resposta", "id": rid, "resposta": text, "fontes": sources, "citadas": sp.cited(text),
                "origem": "gerada", "rotulo": label_generated(prov.modelo), "modelo": prov.modelo,
                "tokens_in": gen.tokens_in, "tokens_out": gen.tokens_out, "custo_usd": cost}

    # ----------------------------------------------------------- cronograma
    def make_plan(self, *, start: str, end: str, weekdays: list[int], minutes: int, goal: str = "", done: list[str] | None = None,
                  consent: bool = False, user_key: str | None = None) -> dict:
        """Cronograma até o Enem. O código monta as datas (`planner.build_plan`); a IA, só com o aceite e um objetivo escrito,
        decide as prioridades (peso por área e assuntos a reforçar), e o que ela devolve é validado antes de valer."""
        try:
            d0, d1 = dt.date.fromisoformat(str(start)), dt.date.fromisoformat(str(end))
            wd = tuple(sorted({int(x) for x in weekdays}))
            mins = int(minutes)
        except (ValueError, TypeError):
            return {"tipo": "erro", "erro": "Datas, dias da semana ou tempo por dia inválidos."}
        err = pl.validate_request(d0, d1, wd, mins)
        if err:
            return {"tipo": "erro", "erro": err}
        goal = re.sub(r"\s+", " ", strip_hidden(goal or "")).strip()
        if len(goal) > 300:
            return {"tipo": "erro", "erro": "O objetivo pode ter até 300 caracteres."}
        if goal:
            verdict = scan_input(goal, self.rules)
            if verdict.blocked:
                self._event("entrada_bloqueada", categorias=",".join(verdict.categories), padroes=",".join(verdict.ids), pontos=verdict.score, onde="cronograma")
                return {"tipo": "bloqueada", "origem": "bloqueada", "rotulo": LABEL_BLOCKED,
                        "resposta": "Não posso seguir esse tipo de pedido. Escreva só o seu objetivo de estudo, por exemplo: \"quero medicina e tenho dificuldade em Matemática\"."}
        topics = [pl.PlanTopic(t.area, t.slug, t.name) for t in self.corpus.topics]
        known = {t.slug for t in topics}
        weights, priority = dict(pl.DEFAULT_WEIGHTS), ()
        summary, tips, origin, note = "", list(pl.DEFAULT_TIPS), "padrao", ""
        need_consent = False
        if goal and not consent:
            need_consent = True
            note = "Para a IA considerar o seu objetivo preciso do seu aceite para enviar o texto ao provedor; este cronograma usa o padrão."
        elif goal and self.over_budget():
            note = "O limite de uso da IA de hoje foi atingido; este cronograma usa o padrão."
        elif goal:
            nonce = sp.new_nonce()
            system = pl.SYSTEM_PLAN.format(nonce=nonce, canary=sp.CANARY)
            try:
                prov = self._provider(user_key)
                gen = prov.generate_with_usage(pl.plan_prompt(topics, goal, (d1 - d0).days / 7, nonce), system=system, max_tokens=700,
                                               student_text=True, consent=True)
                store = next(iter(self.stores.values()))
                store.record_usage(prov.nome, prov.modelo, gen.tokens_in, gen.tokens_out, self.cost(prov.modelo, gen.tokens_in, gen.tokens_out))
                parsed = pl.parse_priorities(gen.text, topics, sp.CANARY)
                weights, priority, summary, tips = parsed["pesos"], parsed["prioridade"], parsed["resumo"], parsed["dicas"] or tips
                origin = "ia"
                self._event("plano_ia")
            except ProviderError as e:
                note = f"A IA não está disponível agora ({_short(e)}); este cronograma usa o padrão."
            except ValueError as e:
                self._event("plano_ia_invalido", motivo=str(e))
                note = "A IA devolveu prioridades que não passaram na conferência; este cronograma usa o padrão."
        if origin == "padrao":
            self._event("plano_padrao")
        plan = pl.build_plan(topics, pl.PlanRequest(d0, d1, wd, mins, weights, priority, frozenset(s for s in (done or []) if s in known)))
        names = {t.slug: t.name for t in topics}
        out = {"tipo": "cronograma", "inicio": d0.isoformat(), "fim": d1.isoformat(), "dias": plan["dias"], "avisos": plan["avisos"] + ([note] if note else []),
               "estatisticas": plan["estatisticas"], "origem": origin,
               "resumo": summary or pl.default_summary(plan["estatisticas"], d0, d1), "dicas": tips[:4],
               "prioridades": {"pesos": {a: round(w * 3, 1) for a, w in weights.items()},
                               "assuntos": [{"slug": s, "nome": names[s]} for s in priority]},
               "precisa_consentimento": need_consent,
               "rotulo": ("Prioridades definidas por inteligência artificial a partir do seu objetivo; as datas e a distribuição são calculadas pelo sistema. "
                          "Não revisado por um professor.") if origin == "ia" else "Cronograma padrão, calculado pelo sistema (sem IA)."}
        return out

    def rate(self, area: str, answer_id: int, useful: bool) -> bool:
        store = self.stores.get(area)
        return bool(store and store.rate_answer(answer_id, useful))

    # ---------------------------------------------------------------- interno
    def _enough(self, ret: Retrieval) -> bool:
        return bool(ret.hits) and ret.coverage >= self.cfg.min_coverage and ret.top_cos >= self.cfg.min_cosine

    def _fallback(self, base: dict, ret: Retrieval, sources: list[dict], reason: str) -> dict:
        return {**base, "tipo": "resposta", "origem": "trechos", "rotulo": LABEL_SOURCES, "resposta": sp.fallback_text(ret.hits, reason),
                "fontes": sources}


def _loads(raw: str) -> list:
    import json
    try:
        return json.loads(raw)
    except ValueError:
        return []


def _short(e: Exception) -> str:
    return re.sub(r"\s+", " ", str(e))[:120]


def build_orchestrator(root: str | Path, data_dir: str | Path | None = None, cfg: AIConfig | None = None,
                       provider_factory: ProviderFactory | None = None, embedder=None, rebuild: bool = False,
                       skills_text: dict[str, str] | None = None) -> Orchestrator:
    """Monta tudo a partir do conteúdo do projeto. Reconstrói o índice de uma área se o conteúdo mudou."""
    from tutor.ai.corpus import load_corpus
    root = Path(root)
    cfg = cfg or AIConfig.load(root / "config" / "ai.yaml")
    corpus = load_corpus(root / "config" / "site_conteudo.yaml", root / "config" / "site_textos", skills_text)
    data = Path(data_dir) if data_dir else root / "data" / "ai"
    stores = {}
    for area in corpus.areas():
        store = AreaStore(data / f"{area}.db" if str(data) != ":memory:" else ":memory:", embedder)
        if rebuild or store.corpus_version != corpus.version or store.count_chunks() == 0:
            store.build(corpus, area)
        stores[area] = store
    return Orchestrator(corpus, stores, Router(corpus), cfg, provider_factory, Rules.load(root / "config" / "ai_regras.yaml"))
