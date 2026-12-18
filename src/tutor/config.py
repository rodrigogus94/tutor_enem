"""Carrega e valida config/limiares.yaml. Nenhum limiar fica fixo no código."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from tutor.engine.bkt import Params


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class EloCfg:
    rating_inicial: float
    k_aluno: float
    k_item: float
    faixa_alvo: tuple[float, float]
    peso_habilidade_geral: float = 0.0
    encolhimento_habilidade: float = 0.0


@dataclass(frozen=True)
class PoliticaCfg:
    limiar_explicacao: float
    limiar_dominio: float
    limiar_prerequisito: float
    faixa_alvo_dominada: tuple[float, float]


@dataclass(frozen=True)
class RevisaoCfg:
    facilidade_inicial: float
    facilidade_minima: float
    qualidade_acerto: int
    qualidade_erro: int


@dataclass(frozen=True)
class AgendaCfg:
    dias: int
    questoes_por_dia: int
    minutos_por_questao: int
    minutos_explicacao: int
    fracao_revisao: float
    fracao_max_revisao: float
    max_por_habilidade_dia: int
    bloco_por_habilidade: int


@dataclass(frozen=True)
class ProvaoCfg:
    dia_minutos: int
    dia_questoes: int
    questoes_montado: int
    questoes_diagnostico: int
    cobertura_minima: float
    tentativas_minimas: int
    janela_estabilidade: int
    variacao_estavel: float


@dataclass(frozen=True)
class RedacaoCfg:
    linhas_zero_ate: int
    linhas_proprias_minimas: int
    divergencia_total: int
    divergencia_competencia: int
    caracteres_por_linha: int
    copia_palavras_seguidas: int
    validacao_minimo_redacoes: int
    validacao_erro_maximo: float
    validacao_totais_distintos: int


@dataclass(frozen=True)
class Thresholds:
    elo: EloCfg
    bkt: Params
    politica: PoliticaCfg
    revisao: RevisaoCfg
    agenda: AgendaCfg
    provao: ProvaoCfg
    redacao: RedacaoCfg


def _section(data: dict, name: str, keys: tuple[str, ...]) -> dict:
    sec = data.get(name)
    if not isinstance(sec, dict):
        raise ConfigError(f"seção ausente: {name}")
    missing = [k for k in keys if k not in sec]
    if missing:
        raise ConfigError(f"{name}: chaves ausentes {missing}")
    return sec


def _band(value, name: str) -> tuple[float, float]:
    if not (isinstance(value, (list, tuple)) and len(value) == 2):
        raise ConfigError(f"{name} deve ter dois valores [baixo, alto]")
    low, high = float(value[0]), float(value[1])
    if not 0.0 < low < high < 1.0:
        raise ConfigError(f"{name} inválida: {value}")
    return low, high


def load_thresholds(path: str | Path) -> Thresholds:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    e = _section(data, "elo", ("rating_inicial", "k_aluno", "k_item", "faixa_alvo"))
    b = _section(data, "bkt", ("p_init", "p_learn", "p_slip", "p_guess"))
    p = _section(data, "politica", (
        "limiar_explicacao", "limiar_dominio", "limiar_prerequisito", "faixa_alvo_dominada"))
    r = _section(data, "revisao_espacada", (
        "facilidade_inicial", "facilidade_minima", "qualidade_acerto", "qualidade_erro"))

    a = _section(data, "agenda", (
        "dias", "questoes_por_dia", "minutos_por_questao", "minutos_explicacao",
        "fracao_revisao", "fracao_max_revisao", "max_por_habilidade_dia", "bloco_por_habilidade"))
    agenda = AgendaCfg(
        int(a["dias"]), int(a["questoes_por_dia"]), int(a["minutos_por_questao"]),
        int(a["minutos_explicacao"]), float(a["fracao_revisao"]), float(a["fracao_max_revisao"]),
        int(a["max_por_habilidade_dia"]), int(a["bloco_por_habilidade"]),
    )
    if min(agenda.dias, agenda.questoes_por_dia, agenda.minutos_por_questao,
           agenda.minutos_explicacao, agenda.max_por_habilidade_dia,
           agenda.bloco_por_habilidade) < 1:
        raise ConfigError("agenda: dias, questões, minutos e máximo por habilidade devem ser >= 1")
    if not 0.0 <= agenda.fracao_revisao <= agenda.fracao_max_revisao <= 1.0:
        raise ConfigError("agenda: é preciso 0 <= fracao_revisao <= fracao_max_revisao <= 1")

    v = _section(data, "provao", (
        "dia_minutos", "dia_questoes", "questoes_montado", "questoes_diagnostico",
        "cobertura_minima", "tentativas_minimas", "janela_estabilidade", "variacao_estavel"))
    provao = ProvaoCfg(
        int(v["dia_minutos"]), int(v["dia_questoes"]), int(v["questoes_montado"]),
        int(v["questoes_diagnostico"]), float(v["cobertura_minima"]), int(v["tentativas_minimas"]),
        int(v["janela_estabilidade"]), float(v["variacao_estavel"]))
    if min(provao.dia_minutos, provao.dia_questoes, provao.questoes_montado,
           provao.questoes_diagnostico, provao.tentativas_minimas, provao.janela_estabilidade) < 1:
        raise ConfigError("provao: durações, quantidades e janelas devem ser >= 1")
    if not (0.0 < provao.cobertura_minima <= 1.0 and 0.0 < provao.variacao_estavel < 1.0):
        raise ConfigError("provao: cobertura_minima em (0,1] e variacao_estavel em (0,1)")

    rd = _section(data, "redacao", (
        "linhas_zero_ate", "linhas_proprias_minimas", "divergencia_total", "divergencia_competencia",
        "caracteres_por_linha", "copia_palavras_seguidas", "validacao_minimo_redacoes",
        "validacao_erro_maximo", "validacao_totais_distintos"))
    redacao = RedacaoCfg(
        int(rd["linhas_zero_ate"]), int(rd["linhas_proprias_minimas"]), int(rd["divergencia_total"]),
        int(rd["divergencia_competencia"]), int(rd["caracteres_por_linha"]), int(rd["copia_palavras_seguidas"]),
        int(rd["validacao_minimo_redacoes"]), float(rd["validacao_erro_maximo"]),
        int(rd["validacao_totais_distintos"]))
    if min(redacao.caracteres_por_linha, redacao.copia_palavras_seguidas, redacao.validacao_minimo_redacoes,
           redacao.validacao_totais_distintos) < 1 or redacao.validacao_erro_maximo <= 0:
        raise ConfigError("redacao: valores devem ser positivos")

    politica = PoliticaCfg(
        float(p["limiar_explicacao"]), float(p["limiar_dominio"]),
        float(p["limiar_prerequisito"]), _band(p["faixa_alvo_dominada"], "faixa_alvo_dominada"),
    )
    if not 0.0 < politica.limiar_explicacao < politica.limiar_dominio <= 1.0:
        raise ConfigError("é preciso 0 < limiar_explicacao < limiar_dominio <= 1")
    if not 0.0 < politica.limiar_prerequisito <= 1.0:
        raise ConfigError("limiar_prerequisito deve estar em (0, 1]")
    try:
        params = Params(float(b["p_init"]), float(b["p_learn"]), float(b["p_slip"]), float(b["p_guess"]))
    except ValueError as exc:
        raise ConfigError(f"bkt: {exc}") from exc
    return Thresholds(
        elo=EloCfg(float(e["rating_inicial"]), float(e["k_aluno"]), float(e["k_item"]),
                   _band(e["faixa_alvo"], "faixa_alvo"),
                   float(e.get("peso_habilidade_geral", 0.0)), float(e.get("encolhimento_habilidade", 0.0))),
        bkt=params,
        politica=politica,
        revisao=RevisaoCfg(float(r["facilidade_inicial"]), float(r["facilidade_minima"]),
                           int(r["qualidade_acerto"]), int(r["qualidade_erro"])),
        agenda=agenda,
        provao=provao,
        redacao=redacao,
    )
