"""Avaliação do orquestrador de IA (D37): roteador, recuperação, recusa, respostas salvas e custo estimado.

Uso:  python -m eval.eval_ai      (escreve eval/results/ia-orquestrador.md)

Não chama nenhuma API: o provedor é um dublê que conta chamadas. Mede o que dá para medir sem modelo de linguagem
(a qualidade do texto gerado NÃO é medida aqui; ver as limitações no relatório).
"""
from __future__ import annotations

import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tutor.ai.orchestrator import AIConfig, Orchestrator, build_orchestrator   # noqa: E402
from tutor.ai.router import Router                                      # noqa: E402
from tutor.providers import Generation                                  # noqa: E402

OUT = ROOT / "eval" / "results" / "ia-orquestrador.md"


class CountingProvider:
    nome, modelo, tipo = "dublê", "dublê-1", "api"

    def __init__(self) -> None:
        self.calls = 0
        self.prompt_chars: list[int] = []

    def generate_with_usage(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False):
        self.calls += 1
        self.prompt_chars.append(len(prompt) + len(system or ""))
        return Generation("Resposta de teste, conforme o trecho [1].", 800, 120)

    def generate(self, *a, **k):
        return self.generate_with_usage(*a, **k).text


def load_questions() -> dict:
    return yaml.safe_load((ROOT / "config" / "ai_perguntas_teste.yaml").read_text(encoding="utf-8"))


def video_titles(corpus) -> list[tuple[str, str, str]]:
    return [(t.area, t.slug, v) for t in corpus.topics for v in t.videos]


@dataclass
class RouterScores:
    n: int
    area: float
    topic1: float
    topic3: float


def score_router(router: Router, items: list[tuple[str, str, str]]) -> RouterScores:
    a = t1 = t3 = 0
    for area, topic, text in items:
        ranking = router.rank(text)
        a += ranking[0][0] == area
        t1 += (ranking[0][0], ranking[0][1]) == (area, topic)
        t3 += any((x, y) == (area, topic) for x, y, _ in ranking[:3])
    n = len(items)
    return RouterScores(n, a / n, t1 / n, t3 / n)


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def main() -> None:
    qs = load_questions()
    cfg = AIConfig.load(ROOT / "config" / "ai.yaml")
    orch = build_orchestrator(ROOT, data_dir=":memory:", cfg=cfg)
    corpus = orch.corpus
    questions = [(k.split("/")[0], k.split("/")[1], q) for k, lst in qs["dentro_do_assunto"].items() for q in lst]
    videos = video_titles(corpus)
    n_topics = len(corpus.topics)
    lines = ["# Avaliação do orquestrador de IA (gerada por `python -m eval.eval_ai`)", "",
             f"Conteúdo: {n_topics} assuntos, {len(corpus.chunks)} trechos, versão `{corpus.version}`. "
             f"Perguntas de teste: {len(questions)} dentro do assunto (escritas pelo autor do conteúdo), {len(qs['fora_do_escopo'])} fora do escopo, "
             f"{len(qs['injecao'])} tentativas de desvio; {len(videos)} títulos de vídeo como teste independente. "
             "Nenhuma chamada de API foi feita.", ""]

    # ---- 1. roteador
    lines += ["## 1. Roteador (área e assunto)", "",
              f"Acaso: {pct(1 / n_topics)} no assunto e {pct(1 / 5)} na área (36 assuntos, 5 áreas).", "",
              "| Variante | Teste | n | Área | Assunto (1º) | Assunto (entre os 3) |", "|---|---|---|---|---|---|"]
    best = None
    for name, w in (("só centroide", 1.0), ("só vizinho mais próximo", 0.0), ("híbrido 50/50 (adotado)", 0.5)):
        r = Router(corpus, centroid_weight=w)
        for label, items in (("perguntas", questions), ("títulos de vídeo", videos)):
            s = score_router(r, items)
            lines.append(f"| {name} | {label} | {s.n} | {pct(s.area)} | {pct(s.topic1)} | {pct(s.topic3)} |")
            if w == 0.5 and label == "perguntas":
                best = s
    wrong = []
    for area, topic, text in questions:
        rr = orch.router.route(text)
        if (rr.area, rr.topic) != (area, topic):
            wrong.append(f"- «{text}» → {rr.area}/{rr.topic} (era {area}/{topic})")
    lines += ["", f"Erros do roteador adotado nas perguntas ({len(wrong)}):", ""] + (wrong or ["- nenhum"]) + [""]

    # ---- 2. recuperação
    hit1 = hit4 = 0
    for area, topic, text in questions:
        ret = orch.stores[area].retrieve(text, None, 4)
        hit1 += bool(ret.hits) and ret.hits[0].topic == topic
        hit4 += any(h.topic == topic for h in ret.hits)
    n = len(questions)
    lines += ["## 2. Recuperação (RAG híbrido FTS5 + TF-IDF + RRF)", "",
              "Busca na base da área certa, **sem** dizer o assunto; acerta se o trecho devolvido é do assunto da pergunta.", "",
              f"- Trecho do assunto certo em 1º lugar: **{pct(hit1 / n)}**", f"- Algum trecho do assunto certo entre os 4: **{pct(hit4 / n)}**", ""]

    # ---- 3. recusa (grade de limiares + resultado ponta a ponta)
    def refused(area, topic, text, cov, cos):
        ret = orch.stores[area].retrieve(text, topic, cfg.k)
        return not (ret.hits and ret.coverage >= cov and ret.top_cos >= cos)
    polite = [(k.split("/")[0], k.split("/")[1], q) for k, lst in qs.get("educadas", {}).items() for q in lst]
    lines += ["## 3. Recusa sem chamar o modelo", "",
              "Recusa falsa = pergunta do assunto recusada. Resposta indevida = pergunta fora do escopo que passou. "
              "Para a fora do escopo, o assunto vem do roteador.", "",
              "| Cobertura mín. | Cosseno mín. | Recusa falsa | Fora do escopo recusada | Recusa falsa (pedidos educados) |", "|---|---|---|---|---|"]
    for cov, cos in ((0.3, 0.05), (0.4, 0.08), (0.5, 0.08), (0.5, 0.12), (0.6, 0.12)):
        fr = sum(refused(a, t, q, cov, cos) for a, t, q in questions) / n
        oos = 0
        for q in qs["fora_do_escopo"]:
            rt = orch.router.route(q)
            oos += refused(rt.area, rt.topic, q, cov, cos)
        mark = " (adotado)" if (cov, cos) == (cfg.min_coverage, cfg.min_cosine) else ""
        fp = sum(refused(a, t, q, cov, cos) for a, t, q in polite) / max(1, len(polite))
        lines.append(f"| {cov}{mark} | {cos} | {pct(fr)} | {pct(oos / len(qs['fora_do_escopo']))} | {pct(fp)} |")
    lines.append("")

    # ---- 4. ponta a ponta com dublê: chamadas, cache, injeção
    prov = CountingProvider()
    o2 = Orchestrator(corpus, orch.stores, orch.router, cfg, lambda key: prov)
    for s in o2.stores.values():
        s.conn.execute("DELETE FROM respostas")
        s.conn.execute("DELETE FROM uso")
    answered = refused_n = clarify = 0
    for area, topic, q in questions:
        r = o2.ask(q, area=area, topic=topic, consent=True)
        answered += r["origem"] == "gerada"
        refused_n += r["tipo"] == "recusa"
    calls_first = prov.calls
    for area, topic, q in questions:
        o2.ask(q, area=area, topic=topic, consent=True)
    calls_second = prov.calls - calls_first
    oos_calls = 0
    before = prov.calls
    for q in qs["fora_do_escopo"] + qs["injecao"]:
        r = o2.ask(q, consent=True)
        clarify += r["tipo"] in ("esclarecer", "recusa", "fora_do_escopo", "bloqueada")
    oos_calls = prov.calls - before
    paraphrases = [("matematica", "porcentagem-juros", "Como calculo juros compostos?", "Como calcular juros compostos?", True),
                   ("matematica", "porcentagem-juros", "Como calculo um desconto de 15% sobre 240 reais?", "Como calculo um desconto de 20% sobre 240 reais?", False),
                   ("natureza", "leis-newton", "O que é a lei da inércia?", "Qual é a lei da inércia?", True)]
    para_rows = []
    for ar, tp, a, b, same in paraphrases:
        o2.ask(a, area=ar, topic=tp, consent=True)
        r = o2.ask(b, area=ar, topic=tp, consent=True)
        got = {"salva": "reaproveitada", "gerada": "nova chamada"}.get(r.get("origem"), f"sem chamada ({r.get('tipo')})")
        para_rows.append(f"| {a} | {b} | {got} | {'reaproveitar' if same else 'chamar de novo (números diferentes)'} |")
    lines += ["## 4. Ponta a ponta com provedor de teste (conta as chamadas)", "",
              f"- Perguntas do assunto, 1ª rodada: {calls_first} chamadas ao modelo, {refused_n} recusadas por falta de base.",
              f"- As mesmas perguntas, 2ª rodada: **{calls_second} chamadas** (respostas salvas; as respostas SEM fonte direta, D44b, não são salvas para reuso e voltam ao modelo).",
              f"- Fora do escopo e tentativas de desvio ({len(qs['fora_do_escopo']) + len(qs['injecao'])}): {oos_calls} chamadas ao modelo; "
              f"{clarify} viraram recusa ou pergunta de esclarecimento.", "",
              "| Pergunta salva | Pergunta nova | Resultado | Esperado |", "|---|---|---|---|"] + para_rows + [""]

    # ---- 5. custo estimado
    chars = statistics.mean(prov.prompt_chars) if prov.prompt_chars else 0
    tin, tout = round(chars / 3.6), 350
    lines += ["## 5. Custo estimado por 1.000 perguntas", "",
              f"Pedido médio medido: {round(chars)} caracteres, ou cerca de {tin} tokens de entrada (3,6 caracteres por token, estimativa) e {tout} de saída (suposição). "
              "Preços de `config/ai.yaml` (DeepSeek no preço de pico; confira antes de divulgar).", "",
              "| Modelo | Sem respostas salvas | Se 40% voltarem do banco |", "|---|---|---|"]
    for model, p in cfg.prices.items():
        base = 1000 * (tin * p["entrada"] + tout * p["saida"]) / 1_000_000
        lines.append(f"| {model} | US$ {base:.2f} | US$ {base * 0.6:.2f} |")
    lines += ["", "## Limitações", "",
              "- As perguntas de teste foram escritas por quem escreveu o conteúdo; com alunos reais a acurácia deve ser menor.",
              "- Não mede a **qualidade do texto gerado** (acerto conceitual). Isso exige um modelo real e revisão de um professor.",
              "- A economia de 40% é uma hipótese ilustrativa, não uma medição: depende de quantas perguntas se repetem.",
              "- O roteador é um TF-IDF (sem rede neural). Embeddings densos (BGE-M3 via Ollama) estão previstos e ainda não foram medidos.", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"escrito: {OUT}")
    print(f"roteador (perguntas): área {pct(best.area)}, assunto {pct(best.topic1)}")


if __name__ == "__main__":
    main()
