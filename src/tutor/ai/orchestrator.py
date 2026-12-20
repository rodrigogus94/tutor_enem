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
from tutor.ai.glossary import Glossary
from tutor.ai.guardrails import guard_output, sanitize_history, scan_input, strip_hidden
from tutor.ai.router import Route, Router
from tutor.ai.rules import Rules
from tutor.ai.scope import Scope
from tutor.ai.scoping import Scoping, load_suggestions
from tutor.ai.store import AreaStore, Retrieval
from tutor.ai.textutil import content_words, question_key
from tutor.providers import Provider, ProviderError

log = logging.getLogger("tutor.ai.seguranca")
DEFAULT_RULES = Path(__file__).resolve().parents[3] / "config" / "ai_regras.yaml"

LABEL_CACHED = "Resposta salva (já gerada antes para uma pergunta igual ou parecida)"
LABEL_SOURCES = "Trechos das fontes do projeto (sem IA)"
LABEL_REFUSE = "Sem base nas fontes"
LABEL_SCOPE = "Fora do escopo: só respondo dúvidas de estudo dos assuntos do site"
LABEL_BLOCKED = "Pedido bloqueado pela segurança"
LABEL_FREE = ("Gerada por inteligência artificial, sem fonte direta nos textos de apoio deste assunto e não revisada por um professor. "
              "Confira com a aula e com um professor.")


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
    check_without_evidence: bool = True   # com o assunto aberto, o aluno aceitou a IA e nenhuma camada achou evidência: a consulta DENTRO/FORA decide (em vez de recusar direto)
    weak_coverage: float = 0.15     # sinal FRACO de escopo: o roteador acha parecido E ao menos esta fração das palavras de conteúdo está nos trechos
    dense_min: float = 0.0          # similaridade densa mínima para valer como evidência de escopo (0 = camada desligada até ser medida)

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
            embeddings_model=str(emb.get("modelo") or ""), embeddings_url=str(emb.get("url") or ""),
            dense_min=float(d.get("escopo", {}).get("denso_minimo", 0.0)), weak_coverage=float(d.get("escopo", {}).get("cobertura_fraca", 0.15)),
            check_without_evidence=bool(d.get("escopo", {}).get("consultar_sem_evidencia", True)))


# provider_factory(user_key) -> Provider. Com `user_key`, devolve o provedor da conta própria do aluno.
ProviderFactory = Callable[[str | None], Provider]


class Orchestrator:
    def __init__(self, corpus: Corpus, stores: dict[str, AreaStore], router: Router, cfg: AIConfig,
                 provider_factory: ProviderFactory | None = None, rules: Rules | None = None, glossary: Glossary | None = None,
                 suggestions: dict[str, list[str]] | None = None) -> None:
        self.corpus, self.stores, self.router, self.cfg = corpus, stores, router, cfg
        self._factory = provider_factory
        self._default: Provider | None = None
        self.rules = rules or Rules.load(DEFAULT_RULES)          # regras de segurança e de escopo (D39), em config/ai_regras.yaml
        self.scope = Scope(self.rules)
        self.glossary = glossary or Glossary.empty()              # como o aluno fala, por assunto (D44b), em config/ai_glossario.yaml
        self.scoping = Scoping(self.glossary, self.scope)
        self.suggestions = suggestions or {}                      # perguntas de exemplo por "área/assunto", para a recusa ajudar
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
        # 2) escopo, parte 1: cumprimento, tarefa que não é estudar e desvio dentro de um pedido de estudo
        if self.scope.is_greeting(question):
            self._event("saudacao")
            return {"tipo": "saudacao", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": self.scope.message("saudacao", here_name)}
        task = self.scope.task(question)
        if task:
            self._event("fora_do_escopo_tarefa", tipo=task)
            return self._refusal("fora_do_escopo", self.scope.message(task, here_name), area, topic, question)
        parts = self.scoping.split(question)
        study = parts.study if parts.dropped else question          # o desvio nunca chega ao modelo: só a parte de estudo segue
        if parts.dropped:
            self._event("desvio_removido", categoria=parts.category, partes=parts.dropped)
            if not self.scoping.has_content(study):                  # não sobrou nada de estudo
                self._event("fora_do_escopo_desvio")
                return self._refusal("fora_do_escopo", self.scope.message("fora_do_escopo", here_name), area, topic, question)
        if not self.scoping.has_content(study) and not history:
            return {"tipo": "erro", "erro": "Diga qual é a dúvida, com algumas palavras do conteúdo (por exemplo: \"O que é tema?\")."}
        # pergunta curta de acompanhamento ("e o delta?", "por quê?"): o assunto vem da conversa, que já passou pelos guardrails
        ctx = study
        if history and len(content_words(study)) <= 2:
            ctx = f"{history[-1]['pergunta']} {study}"
        # 3) em qual assunto cabe a dúvida
        a, t, route = self.route(ctx, area, topic)
        if route is not None:
            unsure = route.score < self.cfg.router_min_confidence or route.margin < self.cfg.router_min_margin
            pick = self._glossary_pick(ctx) if unsure else None
            if pick:
                a, t, route = pick[0], pick[1], None
            elif unsure:
                if route.score < self.cfg.scope_min_score:
                    self._event("fora_do_escopo_assunto")
                    return {"tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": self.scope.message("fora_do_escopo", None)}
                options = [{"area": x, "assunto": y, "nome": self._topic_info(x, y).name} for x, y, _ in route.ranking]
                return {"tipo": "esclarecer", "resposta": "Não tenho certeza de qual assunto é a sua dúvida. Sobre qual deles você quer falar?",
                        "opcoes": options, "roteador": {"score": route.score, "margem": route.margin}}
        # 4) escopo, parte 2: evidências de que a dúvida é de estudo (glossário, conta, trechos), das mais baratas às mais caras
        ranks = dict(self.glossary.ranking(ctx))                      # evidência FORTE do glossário, por assunto
        weak_ranks = dict(self.glossary.ranking(ctx, strong_only=False))
        if ranks and ranks.get(f"{a}/{t}", 0) == 0:                  # o assunto aberto não tem nada a ver, mas outro assunto do site tem
            ba, bt = max(ranks, key=ranks.get).split("/")
            if self._topic_info(ba, bt):
                self._event("escopo_outro_assunto")
                a, t = ba, bt
        info = self._topic_info(a, t)
        store = self.stores[a]
        key = f"{a}/{t}"
        by_glossary = ranks.get(key, 0) > 0
        weak_glossary = not by_glossary and weak_ranks.get(key, 0) > 0
        by_math = a == "matematica" and self.scoping.math_signal(study)
        extra = self.glossary.expansion(ctx, key) if (by_glossary or weak_glossary) else ""
        base = {"assunto": {"area": a, "area_nome": AREA_NAMES.get(a, a), "slug": t, "nome": info.name},
                "roteador": ({"score": route.score, "margem": route.margin} if route else None)}
        if parts.dropped:
            base["desvio_ignorado"] = parts.dropped
        use_cache = not history
        if use_cache:
            found = store.find_answer(t, "duvida", study, self.corpus.version, sp.PROMPT_VERSION, self.cfg.semantic_threshold)
            if found:
                row, sim = found
                store.touch_answer(row["id"])
                return {**base, "tipo": "resposta", "id": row["id"], "resposta": row["resposta"], "fontes": _loads(row["fontes"]),
                        "origem": "salva", "rotulo": LABEL_CACHED, "modelo": row["modelo"], "similaridade": sim,
                        "tokens_in": 0, "tokens_out": 0, "custo_usd": 0.0}
        ret = store.retrieve(ctx, t, self.cfg.k, extra=extra)
        grounded = self._enough(ret, expanded=by_glossary or by_math)
        dense_ok = self.cfg.dense_min > 0 and ret.dense_top >= self.cfg.dense_min
        inside = by_glossary or by_math or grounded or dense_ok
        if by_glossary or by_math:
            self._event("escopo_glossario" if by_glossary else "escopo_matematico")
        needs_check = False
        if parts.dropped and not inside:                                       # houve desvio e o que sobrou não tem evidência FORTE de estudo: recusa
            self._event("fora_do_escopo_desvio")
            return {**base, **self._refusal("fora_do_escopo", self.scope.message("fora_do_escopo", info.name), a, t, question)}
        if not inside:
            weak = weak_glossary or (self.router.rank(ctx)[0][2] >= self.cfg.scope_min_score and ret.coverage >= self.cfg.weak_coverage)
            page_open = bool(here)                                             # o aluno está na página do assunto: sem nenhuma evidência, ainda vale perguntar ao modelo
            if weak or (page_open and consent and self.cfg.check_without_evidence):
                needs_check = True                                             # só o modelo, com o aceite, pode dizer (DENTRO ou FORA)
            else:                                                              # nenhuma evidência, em nenhuma camada: não é estudo do site
                self._event("fora_do_escopo_assunto")
                return {**base, **self._refusal("fora_do_escopo", self.scope.message("fora_do_escopo", info.name), a, t, question)}
        sources = sp.sources_view(ret.hits)
        if not consent:
            if grounded:
                return {**base, "tipo": "resposta", "origem": "trechos", "rotulo": LABEL_SOURCES, "precisa_consentimento": True,
                        "resposta": sp.fallback_text(ret.hits, "Para gerar uma resposta com IA preciso do seu consentimento para enviar a sua pergunta ao provedor."),
                        "fontes": sources}
            return {**base, "tipo": "resposta", "origem": "trechos", "rotulo": LABEL_SOURCES, "precisa_consentimento": True,
                    "resposta": f"Esta dúvida parece ser de «{info.name}», mas os textos de apoio não a cobrem direito. "
                                "Para responder com IA preciso do seu consentimento para enviar a sua pergunta ao provedor.",
                    "fontes": sources[:2]}
        if self.over_budget():
            if grounded:
                return self._fallback(base, ret, sources, "O limite de uso da IA de hoje foi atingido; volte amanhã.")
            return {**base, **self._refusal("recusa", "O limite de uso da IA de hoje foi atingido; volte amanhã. Enquanto isso, reveja a aula e o texto de apoio deste assunto.", a, t, question)}
        if needs_check:
            try:
                inside_by_model = self._classify_scope(study, info, a, user_key)
            except ProviderError as e:
                return {**base, **self._refusal("recusa", f"A IA não está disponível agora ({_short(e)}). Reveja a aula e o texto de apoio deste assunto.", a, t, question)}
            if not inside_by_model:
                self._event("fora_do_escopo_classificador")
                return {**base, **self._refusal("fora_do_escopo", self.scope.message("fora_do_escopo", info.name), a, t, question)}
            self._event("escopo_classificador")
        free = not grounded                                                    # do assunto, mas sem trecho que o fundamente
        nonce = sp.new_nonce()
        system = sp.system_for("duvida_livre" if free else "duvida", info.name, AREA_NAMES.get(a, a), nonce)
        try:
            prov = self._provider(user_key)
            gen = prov.generate_with_usage(sp.doubt_prompt(study, ret.hits, history, nonce, free=free), system=system,
                                           max_tokens=self.cfg.max_tokens_doubt, student_text=True, consent=True)
        except ProviderError as e:
            if free:
                return {**base, **self._refusal("recusa", f"A IA não está disponível agora ({_short(e)}). Reveja a aula e o texto de apoio deste assunto.", a, t, question)}
            return self._fallback(base, ret, sources, f"A IA não está disponível agora ({_short(e)}).")
        cost = self.cost(prov.modelo, gen.tokens_in, gen.tokens_out)
        store.record_usage(prov.nome, prov.modelo, gen.tokens_in, gen.tokens_out, cost)
        usage = {"tokens_in": gen.tokens_in, "tokens_out": gen.tokens_out, "custo_usd": cost}
        if self.rules.scope_token in (gen.text or ""):          # o próprio modelo disse que a pergunta foge do escopo (ou era uma tentativa de desvio)
            self._event("fora_do_escopo_modelo")
            return {**base, **self._refusal("fora_do_escopo", self.scope.message("fora_do_escopo", info.name), a, t, question), **usage}
        if free and sp.NO_BASIS_TOKEN in (gen.text or ""):      # do assunto, mas o modelo não tem como responder com segurança
            self._event("sem_base_modelo")
            return {**base, **self._refusal("recusa", f"Esta dúvida é de «{info.name}», mas não consegui responder com segurança e não há trecho de apoio que a cubra. "
                                                      "Reveja a aula e o texto de apoio deste assunto, ou peça ajuda a um professor.", a, t, question), **usage}
        out = guard_output(gen.text, self.rules, secrets=[system], canary=sp.CANARY, n_sources=len(ret.hits), need_citation=not free)
        if not out.ok:                                          # saída suspeita: não chega ao aluno, volta para os trechos das fontes
            self._event("saida_barrada", motivo="; ".join(out.reasons))
            return self._fallback(base, ret, sources, self.rules.guard_messages.get("resposta_barrada", "Não consegui montar uma resposta segura."))
        if out.changes:
            self._event("saida_limpa", ajuste="; ".join(out.changes))
        text = out.text
        if free:
            self._event("gerada_sem_fonte")
            note = f"Isto não está no texto de apoio de «{info.name}». A explicação abaixo usa conhecimento escolar básico: confira com a aula e com um professor."
            return {**base, "tipo": "resposta", "id": None, "resposta": f"{note}\n\n{text}", "fontes": [], "citadas": [],
                    "origem": "gerada_sem_fonte", "rotulo": LABEL_FREE, "modelo": prov.modelo, **usage}
        rid = None
        if use_cache and not user_key:
            rid = store.save_answer(topic=t, kind="duvida", question=study, answer=text, sources=sources, model=prov.modelo,
                                    provider=prov.nome, corpus_version=self.corpus.version, prompt_version=sp.PROMPT_VERSION,
                                    tokens_in=gen.tokens_in, tokens_out=gen.tokens_out, cost_usd=cost)
        return {**base, "tipo": "resposta", "id": rid, "resposta": text, "fontes": sources, "citadas": sp.cited(text),
                "origem": "gerada", "rotulo": label_generated(prov.modelo), "modelo": prov.modelo, **usage}

    # ----------------------------------------------------------- escopo: apoio
    def _glossary_pick(self, text: str) -> tuple[str, str] | None:
        """Assunto indicado pelo glossário quando o roteador não tem certeza: só vale se UM assunto tem mais evidência que os demais."""
        rk = self.glossary.ranking(text)
        if not rk or (len(rk) > 1 and rk[0][1] == rk[1][1]):
            return None
        a, t = rk[0][0].split("/")
        return (a, t) if self._topic_info(a, t) else None

    def _classify_scope(self, study: str, info: Topic, area: str, user_key: str | None) -> bool:
        """Último recurso, só com o aceite: o modelo responde DENTRO ou FORA. Conta no orçamento; o texto vai entre marcas sorteadas."""
        nonce = sp.new_nonce()
        prov = self._provider(user_key)
        gen = prov.generate_with_usage(sp.scope_prompt(study, nonce), system=sp.system_scope(info.name, AREA_NAMES.get(area, area), nonce, info.description),
                                       max_tokens=80, student_text=True, consent=True)
        self.stores[area].record_usage(prov.nome, prov.modelo, gen.tokens_in, gen.tokens_out, self.cost(prov.modelo, gen.tokens_in, gen.tokens_out))
        return sp.scope_says_inside(gen.text)

    def suggest(self, area: str | None, topic: str | None, question: str = "", n: int = 3) -> list[str]:
        """Até `n` perguntas de exemplo do assunto (as que o aluno ainda não fez), para a recusa ajudar."""
        if not (area and topic):
            return []
        asked = question_key(question)
        return [q for q in self.suggestions.get(f"{area}/{topic}", []) if question_key(q) != asked][:n]

    def _refusal(self, tipo: str, text: str, area: str | None, topic: str | None, question: str) -> dict:
        """Recusa que ajuda: a mensagem e 2 ou 3 perguntas reais do assunto para tentar."""
        tips = self.suggest(area, topic, question)
        if tips:
            text = f"{text}\n\nTente assim: " + " · ".join(f"«{q}»" for q in tips)
        if tipo == "recusa":
            return {"tipo": "recusa", "origem": "recusa", "rotulo": LABEL_REFUSE, "resposta": text, "sugestoes": tips}
        return {"tipo": "fora_do_escopo", "origem": "escopo", "rotulo": LABEL_SCOPE, "resposta": text, "sugestoes": tips}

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
    def _enough(self, ret: Retrieval, expanded: bool = False) -> bool:
        """Os trechos cobrem a pergunta? `expanded`: conta também os termos de apoio do glossário (só quando o glossário já provou o escopo)."""
        cov = ret.coverage_x if expanded else ret.coverage
        return bool(ret.hits) and cov >= self.cfg.min_coverage and ret.top_cos >= self.cfg.min_cosine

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
    gloss_path = root / "config" / "ai_glossario.yaml"
    return Orchestrator(corpus, stores, Router(corpus), cfg, provider_factory, Rules.load(root / "config" / "ai_regras.yaml"),
                        Glossary.load(gloss_path) if gloss_path.is_file() else None, load_suggestions(root))
