"""Serviço local de IA (FastAPI), chamado pelo site em PHP e pelo app de questões.

Escuta só em 127.0.0.1 e exige o segredo compartilhado (`X-AI-Token`): quem chama é o servidor do site, nunca o
navegador do aluno. A chave do provedor fica só no ambiente deste processo. A chave de uma conta que o aluno conectou
chega por cabeçalho (`X-AI-User-Key`), é usada numa chamada e nunca é gravada nem registrada. Nada do texto do aluno vai para log.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from tutor.ai.orchestrator import AIConfig, Orchestrator, build_orchestrator
from tutor.providers import ProviderError, build_provider, load_provider_configs


class Turn(BaseModel):
    pergunta: str = Field(max_length=600)
    resposta: str = Field(max_length=4000)


class Ask(BaseModel):
    pergunta: str = Field(max_length=700)
    area: str | None = Field(default=None, max_length=40)
    assunto: str | None = Field(default=None, max_length=80)
    consentimento: bool = False
    historico: list[Turn] = Field(default_factory=list, max_length=2)


class PlanAsk(BaseModel):
    inicio: str = Field(max_length=10)
    fim: str = Field(max_length=10)
    dias_semana: list[int] = Field(min_length=1, max_length=7)
    minutos: int
    objetivo: str = Field(default="", max_length=400)
    concluidos: list[str] = Field(default_factory=list, max_length=80)
    consentimento: bool = False


class Rate(BaseModel):
    area: str = Field(max_length=40)
    id: int
    util: bool


def make_provider_factory(root: Path, cfg: AIConfig, env=None):
    """Fábrica de provedores: o padrão do `config/ai.yaml` e, com chave do aluno, o da conta própria (OpenRouter)."""
    env = os.environ if env is None else env
    cfgs = load_provider_configs(root / "config" / "provedores.yaml")

    def factory(user_key: str | None):
        if user_key:
            base = cfgs.get(cfg.own_account_provider)
            if base is None:
                raise ProviderError("conta própria não configurada em config/provedores.yaml")
            return build_provider(base, env={base.chave_env or "KEY": user_key}, enabled=True)
        base = cfgs.get(cfg.default_provider)
        if base is None:
            raise ProviderError(f"provedor desconhecido: {cfg.default_provider}")
        return build_provider(base, env=env, enabled=True)
    return factory


def create_ai_app(orch: Orchestrator, token: str) -> FastAPI:
    if len(token) < 16:
        raise ValueError("TUTOR_AI_TOKEN deve ter pelo menos 16 caracteres")
    app = FastAPI(title="Tutor Enem IA", docs_url=None, redoc_url=None, openapi_url=None)

    def guard(x_ai_token: str | None) -> None:
        if not x_ai_token or not hmac.compare_digest(x_ai_token.encode(), token.encode()):
            raise HTTPException(401, "não autorizado")

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/ai/estado")
    def estado(x_ai_token: str | None = Header(default=None)):
        guard(x_ai_token)
        return orch.state()

    @app.post("/ai/perguntar")
    def perguntar(body: Ask, x_ai_token: str | None = Header(default=None), x_ai_user_key: str | None = Header(default=None)):
        guard(x_ai_token)
        history = [t.model_dump() for t in body.historico] or None
        return orch.ask(body.pergunta, area=body.area, topic=body.assunto, consent=body.consentimento,
                        user_key=(x_ai_user_key or None), history=history)

    @app.post("/ai/cronograma")
    def cronograma(body: PlanAsk, x_ai_token: str | None = Header(default=None), x_ai_user_key: str | None = Header(default=None)):
        guard(x_ai_token)
        return orch.make_plan(start=body.inicio, end=body.fim, weekdays=body.dias_semana, minutes=body.minutos, goal=body.objetivo,
                              done=[s[:80] for s in body.concluidos], consent=body.consentimento, user_key=(x_ai_user_key or None))

    @app.post("/ai/util")
    def util(body: Rate, x_ai_token: str | None = Header(default=None)):
        guard(x_ai_token)
        return {"ok": orch.rate(body.area, body.id, body.util)}

    return app


def build_service(root: str | Path, token: str | None = None, data_dir: str | Path | None = None, env=None) -> FastAPI:
    root = Path(root)
    cfg = AIConfig.load(root / "config" / "ai.yaml")
    from tutor.ai.embedding import build_embedder
    embedder = build_embedder(cfg.embeddings_model, cfg.embeddings_url)
    orch = build_orchestrator(root, data_dir=data_dir, cfg=cfg, provider_factory=make_provider_factory(root, cfg, env),
                              embedder=embedder)
    return create_ai_app(orch, token or (env or os.environ).get("TUTOR_AI_TOKEN", ""))
