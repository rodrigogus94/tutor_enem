"""Simulador de alunos para comparar o motor (Elo + BKT) com uma regra por nível.

O aluno simulado tem uma habilidade verdadeira `theta` (escondida dos sistemas) que
cresce com a prática. Os sistemas só veem acertos e erros. Todas as suposições do
simulador estão nos parâmetros e são registradas no relatório.

Atenção à validade: o aluno simulado é um modelo, não gente. Os números mostram o
comportamento do motor sob estas suposições; não provam o efeito em alunos reais.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace
from pathlib import Path

from eval import metrics
from tutor.config import Thresholds, load_thresholds
from tutor.engine import bkt, elo
from tutor.engine.tutor import AdaptiveTutor

ROOT = Path(__file__).resolve().parent.parent
SKILL = "H"
LEARNING_MODELS = ("uniforme", "zpd")


PROMPT_MASTERY_THRESHOLD = 0.85   # valor do prompt: referência fixa da avaliação


def default_thresholds() -> Thresholds:
    """Limiares do arquivo de configuração, com o limiar de domínio fixado na referência
    do prompt (0,85). Assim os resultados da avaliação continuam reproduzíveis depois da
    decisão D14 (adotar 0,80): o limiar adotado entra como variante nas comparações."""
    cfg = load_thresholds(ROOT / "config" / "limiares.yaml")
    return replace(cfg, politica=replace(cfg.politica, limiar_dominio=PROMPT_MASTERY_THRESHOLD),
                   elo=replace(cfg.elo, peso_habilidade_geral=0.0, encolhimento_habilidade=0.0))   # habilidades independentes (D22)


# ---------- verdade do aluno simulado ----------
@dataclass(frozen=True)
class Truth:
    guess: float = 0.20   # 5 alternativas
    slip: float = 0.05

    def p_correct(self, theta: float, b: float) -> float:
        s = 1.0 / (1.0 + math.exp(-(theta - b)))
        return self.guess + (1.0 - self.guess - self.slip) * s

    def mastery_theta(self, b_ref: float, target: float = 0.85) -> float:
        s = (target - self.guess) / (1.0 - self.guess - self.slip)
        return b_ref + math.log(s / (1.0 - s))

    def is_mastered(self, theta: float, b_ref: float, target: float = 0.85) -> bool:
        return theta >= self.mastery_theta(b_ref, target)


def learning_gain(model: str, theta: float, b: float) -> float:
    """Ganho de habilidade por questão praticada.

    uniforme: independe da dificuldade do item (não favorece nenhum sistema).
    zpd: aprende mais com itens perto do nível atual (zona de desenvolvimento proximal).
    """
    if model == "uniforme":
        return 0.05
    if model == "zpd":
        return 0.10 * math.exp(-((b - theta) ** 2) / (2 * 0.8 ** 2))
    raise ValueError(f"modelo de aprendizagem desconhecido: {model}")


def make_bank(n_items: int, seed: int, calib_noise: float = 0.3) -> list[dict]:
    """Banco sintético: `b_true` é a dificuldade real; `b_known` é o que o sistema
    enxerga (calibração do Inep com erro)."""
    rng = random.Random(f"banco-{seed}")
    bank = []
    for i in range(n_items):
        b = rng.uniform(-2.5, 2.5)
        bank.append({"id": i, "b_true": b, "b_known": b + rng.gauss(0.0, calib_noise)})
    return bank


# ---------- políticas comparadas ----------
class AdaptivePolicy:
    """Elo + BKT + política do projeto (o motor real, sem atalhos)."""

    name = "adaptativo"
    elo_gate = True
    use_bkt = True

    def __init__(self, bank: list[dict], thr: Thresholds, seed: int) -> None:
        self.thr = thr
        items = {b["id"]: (SKILL, elo.item_rating_from_irt_b(b["b_known"])) for b in bank}
        self.tutor = AdaptiveTutor(thr, items, elo_gate=self.elo_gate, use_bkt=self.use_bkt)

    def choose(self) -> int | None:
        return self.tutor.next_item(SKILL)

    def predictions(self, item: int) -> dict[str, float]:
        return {
            "elo": self.tutor.predict(item),
            "bkt": bkt.predict_correct(self.tutor.p(SKILL), self.thr.bkt),
        }

    def observe(self, item: int, correct: bool) -> None:
        self.tutor.answer(item, correct)

    def declared(self) -> bool:
        return self.tutor.mastery(SKILL) >= self.thr.politica.limiar_dominio

    def mastery_estimate(self) -> float:
        return self.tutor.mastery(SKILL)

    def rating(self) -> float:
        return self.tutor.student_rating(SKILL)


class BktOnlyPolicy(AdaptivePolicy):
    """Ablation: o mesmo motor sem a confirmação do Elo (domínio = só BKT)."""

    name = "adaptativo_so_bkt"
    elo_gate = False


class EloOnlyPolicy(AdaptivePolicy):
    """Ablation: o mesmo motor sem o BKT (domínio = só a P(acerto) do Elo no item típico)."""

    name = "adaptativo_so_elo"
    use_bkt = False


class LevelRulePolicy:
    """Regra por nível: 3 níveis de dificuldade; sobe com 3 acertos seguidos, desce com
    2 erros seguidos; declara domínio com 3 acertos seguidos no nível mais alto."""

    name = "regra_por_nivel"
    UP, DOWN, LEVELS = 3, 2, 3

    def __init__(self, bank: list[dict], thr: Thresholds, seed: int) -> None:
        ordered = sorted(bank, key=lambda b: b["b_known"])
        size = math.ceil(len(ordered) / self.LEVELS)
        self.pool = [[b["id"] for b in ordered[i * size:(i + 1) * size]] for i in range(self.LEVELS)]
        self.level_of = {i: lv for lv, ids in enumerate(self.pool) for i in ids}
        self.rng = random.Random(f"regra-{seed}")
        self.level, self.streak, self.err_streak = 0, 0, 0
        self.hits = [0] * self.LEVELS
        self.total = [0] * self.LEVELS
        self.seen: set[int] = set()
        self._declared = False

    def choose(self) -> int | None:
        for lv in sorted(range(self.LEVELS), key=lambda x: (abs(x - self.level), x)):
            free = [i for i in self.pool[lv] if i not in self.seen]
            if free:
                return self.rng.choice(free)
        return None

    def predictions(self, item: int) -> dict[str, float]:
        lv = self.level_of[item]
        return {"acerto_por_nivel": (self.hits[lv] + 1.0) / (self.total[lv] + 2.0)}

    def observe(self, item: int, correct: bool) -> None:
        lv = self.level_of[item]
        self.seen.add(item)
        self.total[lv] += 1
        self.hits[lv] += int(correct)
        if correct:
            self.streak, self.err_streak = self.streak + 1, 0
            if self.streak >= self.UP:
                if self.level == self.LEVELS - 1:
                    self._declared = True
                else:
                    self.level += 1
                self.streak = 0
        else:
            self.streak, self.err_streak = 0, self.err_streak + 1
            if self.err_streak >= self.DOWN and self.level > 0:
                self.level, self.err_streak = self.level - 1, 0

    def declared(self) -> bool:
        return self._declared

    def mastery_estimate(self) -> float:
        if self._declared:
            return 1.0
        return (self.level + min(self.streak, self.UP) / self.UP) / self.LEVELS

    def rating(self) -> float | None:
        return None


POLICIES = (AdaptivePolicy, LevelRulePolicy)


# ---------- execução ----------
PROBES_PER_STEP = 2


def _run_student(policy, truth: Truth, bank: list[dict], theta0: float, horizon: int,
                 learning: str, rng: random.Random, b_ref: float,
                 probe_rng: random.Random) -> dict:
    b_true = {b["id"]: b["b_true"] for b in bank}
    theta = theta0
    rec = {"preds": [], "labels": [], "mastery_est": [], "mastery_true": [],
           "declared_at": None, "declared_true": None, "true_at": None, "rating_err": [],
           "probe_preds": [], "probe_labels": []}
    for k in range(1, horizon + 1):
        item = policy.choose()
        if item is None:
            break
        preds = policy.predictions(item)
        # Sondas: itens aleatórios, avaliados só para medir a previsão. Não alteram
        # o aluno nem o sistema (usam um gerador de números próprio).
        for _ in range(PROBES_PER_STEP):
            probe = probe_rng.choice(bank)["id"]
            rec["probe_preds"].append(policy.predictions(probe))
            rec["probe_labels"].append(int(probe_rng.random() < truth.p_correct(theta, b_true[probe])))
        correct = rng.random() < truth.p_correct(theta, b_true[item])
        policy.observe(item, correct)
        theta += learning_gain(learning, theta, b_true[item])
        mastered = truth.is_mastered(theta, b_ref)
        rec["preds"].append(preds)
        rec["labels"].append(int(correct))
        rec["mastery_est"].append(policy.mastery_estimate())
        rec["mastery_true"].append(int(mastered))
        if rec["true_at"] is None and mastered:
            rec["true_at"] = k
        if rec["declared_at"] is None and policy.declared():
            rec["declared_at"], rec["declared_true"] = k, mastered
        r = policy.rating()
        if r is not None:
            rec["rating_err"].append(r - (1500.0 + 400.0 / math.log(10) * theta))
    return rec


def _aggregate(runs: list[dict], horizon: int) -> dict:
    declared = [r for r in runs if r["declared_at"] is not None]
    reached = [r for r in runs if r["true_at"] is not None]
    both = [r for r in declared if r["true_at"] is not None]
    out = {
        "tentativas_ate_declarar": metrics.summarize([r["declared_at"] for r in declared]),
        "taxa_declarou": len(declared) / len(runs),
        "precisao_declaracao": (
            sum(1 for r in declared if r["declared_true"]) / len(declared) if declared else None
        ),
        "tentativas_ate_dominio_real": metrics.summarize([r["true_at"] for r in reached]),
        "taxa_dominio_real": len(reached) / len(runs),
        # dos que dominaram de fato, quantos foram declarados já dominando (acerto da declaração)
        "revocacao_declaracao": (
            sum(1 for r in reached if r["declared_true"]) / len(reached) if reached else None
        ),
        "defasagem_vs_dominio_real": metrics.summarize([r["declared_at"] - r["true_at"] for r in both]),
        "brier_dominio": metrics.brier(
            [p for r in runs for p in r["mastery_est"]], [y for r in runs for y in r["mastery_true"]]
        ),
    }
    labels = [y for r in runs for y in r["labels"]]
    out["previsao"] = {}
    for name in runs[0]["preds"][0]:
        probs = [p[name] for r in runs for p in r["preds"]]
        out["previsao"][name] = {
            "auc": metrics.auc(probs, labels), "log_loss": metrics.log_loss(probs, labels),
        }
    probe_labels = [y for r in runs for y in r["probe_labels"]]
    out["previsao_sonda"] = {}
    for name in runs[0]["probe_preds"][0]:
        probs = [p[name] for r in runs for p in r["probe_preds"]]
        out["previsao_sonda"][name] = {
            "auc": metrics.auc(probs, probe_labels),
            "log_loss": metrics.log_loss(probs, probe_labels),
        }
    errs = [e for r in runs for e in r["rating_err"]]
    if errs:
        out["erro_rating_elo_pontos"] = {
            "rmse": math.sqrt(sum(e * e for e in errs) / len(errs)),
            "vies": sum(errs) / len(errs),
        }
    return out


def run_comparison(n_students: int = 300, horizon: int = 60, seed: int = 2026,
                   learning: str = "uniforme", n_items: int = 120,
                   adaptive_variants: dict[str, Thresholds] | None = None,
                   only: tuple[str, ...] | None = None, include_ablation: bool = False) -> dict:
    """Compara o motor adaptativo (e variantes de limiares) com a regra por nível.

    `adaptive_variants`: {rótulo: limiares} para rodar o mesmo motor com outros
    parâmetros (por exemplo, BKT calibrado)."""
    if learning not in LEARNING_MODELS:
        raise ValueError(f"learning deve ser um de {LEARNING_MODELS}")
    base = default_thresholds()
    truth = Truth()
    bank = make_bank(n_items, seed)
    b_ref = sorted(b["b_true"] for b in bank)[len(bank) // 2]
    systems = [("adaptativo", AdaptivePolicy, base)]
    systems += [(lab, AdaptivePolicy, thr) for lab, thr in (adaptive_variants or {}).items()]
    if include_ablation:
        systems += [("adaptativo_so_bkt", BktOnlyPolicy, base), ("adaptativo_so_elo", EloOnlyPolicy, base)]
    systems += [("regra_por_nivel", LevelRulePolicy, base)]
    if only is not None:
        systems = [s for s in systems if s[0] in only]
    result = {"parametros": {
        "n_alunos": n_students, "horizonte_questoes": horizon, "semente": seed,
        "aprendizagem": learning, "itens_no_banco": n_items,
        "theta_inicial": "N(-0.8, 1.0)", "acerto_ao_acaso": truth.guess, "deslize": truth.slip,
        "dominio_real": "P(acerto) >= 0,85 no item mediano", "ruido_calibracao_logit": 0.3,
        "sondas_por_questao": PROBES_PER_STEP,
    }, "politicas": {}}
    for label, make, thr in systems:
        runs = []
        for s in range(n_students):
            theta0 = random.Random(f"{seed}-{s}-theta").gauss(-0.8, 1.0)
            rng = random.Random(f"{seed}-{s}-{label}-resp")
            probe_rng = random.Random(f"{seed}-{s}-{label}-sonda")
            policy = make(bank, thr, seed=f"{seed}-{s}")
            runs.append(_run_student(policy, truth, bank, theta0, horizon, learning, rng,
                                     b_ref, probe_rng))
        result["politicas"][label] = _aggregate(runs, horizon)
    return result


def with_bkt(thr: Thresholds, params: bkt.Params) -> Thresholds:
    return replace(thr, bkt=params)
