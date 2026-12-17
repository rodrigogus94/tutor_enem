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
class Thresholds:
    elo: EloCfg
    bkt: Params
    politica: PoliticaCfg
    revisao: RevisaoCfg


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
                   _band(e["faixa_alvo"], "faixa_alvo")),
        bkt=params,
        politica=politica,
        revisao=RevisaoCfg(float(r["facilidade_inicial"]), float(r["facilidade_minima"]),
                           int(r["qualidade_acerto"]), int(r["qualidade_erro"])),
    )
