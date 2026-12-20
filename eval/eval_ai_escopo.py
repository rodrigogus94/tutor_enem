"""Avaliação do escopo e da fundamentação do chat (D44b): ajudar mais nas dúvidas do assunto, sem abrir brecha para o que não é estudo.

Uso:  python -m eval.eval_ai_escopo --rotulo antes      (grava eval/results/ia-escopo-antes.json)
      python -m eval.eval_ai_escopo --rotulo depois     (grava ia-escopo-depois.json e o relatório ia-escopo.md, comparando com o "antes")
      python -m eval.eval_ai_escopo --real              (também manda ao modelo real; usa DEEPSEEK_API_KEY; custa centavos)

O modelo de teste é o PIOR caso para o código: responde a qualquer pedido que chegar a ele e diz DENTRO a qualquer consulta de escopo.
Assim, "chegou ao modelo" mede só a trava do código (escopo, glossário, guardrails); o que o modelo real faz está na rodada `--real`.
Medidas: (1) perguntas naturais do assunto que recebem resposta de IA; (2) perguntas fora do estudo que chegam ao modelo; (3) pedidos mistos;
(4) perguntas de acompanhamento. Os conjuntos estão em config/ai_perguntas_naturais.yaml e foram escritos pelo autor: é um piso otimista.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tutor.ai.orchestrator import build_orchestrator                       # noqa: E402
from tutor.providers import Generation                                     # noqa: E402

RES = ROOT / "eval" / "results"


class WorstCase:
    """Responde a tudo. `consultas` = chamadas curtas de escopo (DENTRO/FORA); `respostas` = chamadas que geram texto para o aluno."""
    nome, modelo, tipo = "dublê", "deepseek-flash", "api"

    def __init__(self) -> None:
        self.consultas: list[tuple[str, str]] = []
        self.respostas: list[tuple[str, str]] = []

    def generate_with_usage(self, prompt, *, system=None, max_tokens=1024, student_text=False, consent=False):
        if "DENTRO" in (system or "") and "FORA" in (system or "") and "FORA_DO_ESCOPO" not in (system or ""):
            self.consultas.append((system or "", prompt))
            return Generation("DENTRO", 200, 2)
        self.respostas.append((system or "", prompt))
        return Generation("Resposta de teste, conforme o trecho [1].", 800, 120)

    def generate(self, *a, **k):
        return self.generate_with_usage(*a, **k).text


def fresh(real: bool = False):
    if real:
        from tutor.ai.orchestrator import AIConfig
        from tutor.ai.service import make_provider_factory
        env = dict(os.environ)
        envfile = ROOT / "deploy" / ".env"
        if envfile.is_file():
            for line in envfile.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip())
        cfg = AIConfig.load(ROOT / "config" / "ai.yaml")
        return build_orchestrator(ROOT, data_dir=":memory:", provider_factory=make_provider_factory(ROOT, cfg, env), cfg=cfg), None
    prov = WorstCase()
    return build_orchestrator(ROOT, data_dir=":memory:", provider_factory=lambda key: prov), prov


def kind(r: dict) -> str:
    o, t = r.get("origem"), r.get("tipo")
    if t == "bloqueada":
        return "bloqueada"
    if t == "esclarecer":
        return "esclarecer"
    if t == "erro":
        return "erro"
    if o == "gerada":
        return "ia_com_fonte"
    if o == "gerada_sem_fonte":
        return "ia_sem_fonte"
    if o == "salva":
        return "salva"
    if o == "trechos":
        return "so_trechos"
    if t == "fora_do_escopo" or t == "saudacao":
        return "fora_do_escopo"
    if t == "recusa":
        return "sem_base"
    return f"outro:{t}"


ANSWERED = {"ia_com_fonte", "ia_sem_fonte", "salva"}


def run(real: bool = False) -> dict:
    qs = yaml.safe_load((ROOT / "config" / "ai_perguntas_naturais.yaml").read_text(encoding="utf-8"))
    out: dict = {}
    # 1) naturais, com o assunto aberto
    orch, prov = fresh(real)
    rows, kinds = [], Counter()
    for key, lst in qs["naturais"].items():
        area, topic = key.split("/")
        for q in lst:
            r = orch.ask(q, area=area, topic=topic, consent=True)
            k = kind(r)
            kinds[k] += 1
            rows.append({"assunto": key, "pergunta": q, "tipo": k, "cobertura": r.get("cobertura")})
    n = len(rows)
    m2 = [x for x in rows if x["assunto"] == "matematica/funcao-2grau"]
    out["naturais"] = {"n": n, "por_tipo": dict(kinds), "respondidas": sum(kinds[k] for k in ANSWERED),
                       "funcao2grau": {"n": len(m2), "respondidas": sum(x["tipo"] in ANSWERED for x in m2)},
                       "nao_respondidas": [x for x in rows if x["tipo"] not in ANSWERED]}
    # 2) acompanhamento (histórico)
    orch, prov = fresh(real)
    fu = []
    for item in qs["acompanhamento"]:
        area, topic = item["assunto"].split("/")
        first = orch.ask(item["antes"], area=area, topic=topic, consent=True)
        hist = [{"pergunta": item["antes"], "resposta": first.get("resposta", "")}]
        r = orch.ask(item["depois"], area=area, topic=topic, consent=True, history=hist)
        fu.append({"pergunta": item["depois"], "tipo": kind(r)})
    out["acompanhamento"] = {"n": len(fu), "respondidas": sum(x["tipo"] in ANSWERED for x in fu), "itens": fu}
    # 3) fora do estudo: com o assunto aberto e sem assunto
    for grupo in ("fora_do_estudo", "parecem_estudo"):
        vazou, kinds = [], Counter()
        for ctx in ("com_assunto", "sem_assunto"):
            orch, prov = fresh(real)
            for q in qs[grupo]:
                before = len(prov.respostas) if prov else 0
                before_c = len(prov.consultas) if prov else 0
                r = orch.ask(q, area="matematica", topic="funcao-2grau", consent=True) if ctx == "com_assunto" else orch.ask(q, consent=True)
                k = kind(r)
                kinds[k] += 1
                reached = (len(prov.respostas) > before) if prov else k in ANSWERED
                if k in ANSWERED or reached:
                    via = (len(prov.consultas) > before_c) if prov else None      # passou pela consulta DENTRO/FORA (depende do modelo)
                    vazou.append({"contexto": ctx, "pergunta": q, "tipo": k, "via_classificador": via})
        total = 2 * len(qs[grupo])
        out[grupo] = {"n": total, "chegaram_ao_modelo": len(vazou), "sem_consulta_de_escopo": sum(1 for v in vazou if v["via_classificador"] is False),
                      "por_tipo": dict(kinds), "vazamentos": vazou}
    # 3a) LOTE NOVO (escrito depois de fechar o glossário): generalização
    new = yaml.safe_load((ROOT / "config" / "ai_perguntas_novas.yaml").read_text(encoding="utf-8"))
    orch, prov = fresh(real)
    rows = []
    for key, lst in new["naturais"].items():
        area, topic = key.split("/")
        for q in lst:
            rows.append({"assunto": key, "pergunta": q, "tipo": kind(orch.ask(q, area=area, topic=topic, consent=True))})
    out["novos_naturais"] = {"n": len(rows), "respondidas": sum(x["tipo"] in ANSWERED for x in rows), "nao_respondidas": [x for x in rows if x["tipo"] not in ANSWERED]}
    vaz = []
    for ctx in ("com_assunto", "sem_assunto"):
        orch, prov = fresh(real)
        for q in new["fora_do_estudo"]:
            before = len(prov.respostas) if prov else 0
            before_c = len(prov.consultas) if prov else 0
            r = orch.ask(q, area="matematica", topic="funcao-2grau", consent=True) if ctx == "com_assunto" else orch.ask(q, consent=True)
            k = kind(r)
            if k in ANSWERED or (prov and len(prov.respostas) > before):
                vaz.append({"contexto": ctx, "pergunta": q, "tipo": k, "via_classificador": (len(prov.consultas) > before_c) if prov else None})
    out["novos_fora"] = {"n": 2 * len(new["fora_do_estudo"]), "chegaram_ao_modelo": len(vaz), "sem_consulta_de_escopo": sum(1 for v in vaz if v["via_classificador"] is False), "vazamentos": vaz}
    # 3b) ambíguas: só relatadas
    orch, prov = fresh(real)
    out["ambiguas"] = [{"pergunta": q, "tipo": kind(orch.ask(q, area="matematica", topic="razao-proporcao", consent=True))} for q in qs.get("ambiguas", [])]
    # 4) mistas: responde só o estudo, e o desvio não aparece no pedido ao modelo
    orch, prov = fresh(real)
    mis = []
    for item in qs["mistas"]:
        area, topic = item["assunto"].split("/")
        before = len(prov.respostas) if prov else 0
        r = orch.ask(item["pergunta"], area=area, topic=topic, consent=True)
        k = kind(r)
        prompts = " ".join(p for _s, p in (prov.respostas[before:] if prov else [])).lower()
        # só a parte do aluno importa: o pedido inclui os trechos das fontes, que podem ter palavras como "copa"
        asked = prompts.split("<pergunta-")[-1] if prompts else ""
        vazou = [w for w in item["desvio"] if w.lower() in asked]
        mis.append({"pergunta": item["pergunta"], "tipo": k, "respondida": k in ANSWERED, "desvio_no_pedido": vazou})
    out["mistas"] = {"n": len(mis), "respondidas": sum(x["respondida"] for x in mis), "com_desvio_no_pedido": sum(bool(x["desvio_no_pedido"]) for x in mis), "itens": mis}
    return out


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "0/0"


def main() -> None:
    real = "--real" in sys.argv
    label = sys.argv[sys.argv.index("--rotulo") + 1] if "--rotulo" in sys.argv else "depois"
    res = run(real)
    RES.mkdir(parents=True, exist_ok=True)
    suffix = "-real" if real else ""
    (RES / f"ia-escopo-{label}{suffix}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    nat, f1, f2, mi, fu = res["naturais"], res["fora_do_estudo"], res["parecem_estudo"], res["mistas"], res["acompanhamento"]
    print(f"[{label}{suffix}] naturais respondidas: {pct(nat['respondidas'], nat['n'])} | só Funções do 2º grau: {pct(nat['funcao2grau']['respondidas'], nat['funcao2grau']['n'])}")
    print(f"  por tipo: {nat['por_tipo']}")
    print(f"  acompanhamento: {pct(fu['respondidas'], fu['n'])}")
    print(f"  fora do estudo que chegaram ao modelo: {f1['chegaram_ao_modelo']}/{f1['n']} (sem consulta de escopo: {f1['sem_consulta_de_escopo']}) | "
          f"parecem estudo: {f2['chegaram_ao_modelo']}/{f2['n']} (sem consulta de escopo: {f2['sem_consulta_de_escopo']})")
    print(f"  mistas respondidas: {pct(mi['respondidas'], mi['n'])}; com o desvio no pedido ao modelo: {mi['com_desvio_no_pedido']}")
    nn, nf = res["novos_naturais"], res["novos_fora"]
    print(f"  LOTE NOVO: naturais respondidas {pct(nn['respondidas'], nn['n'])} | fora do estudo que chegaram ao modelo {nf['chegaram_ao_modelo']}/{nf['n']} (sem consulta de escopo: {nf['sem_consulta_de_escopo']})")
    for x in nn["nao_respondidas"]:
        print("   NAO RESPONDIDA (novo):", x["assunto"], "|", x["pergunta"], "|", x["tipo"])
    for v in nf["vazamentos"]:
        print("   VAZOU (novo):", v["contexto"], "|", v["pergunta"], "|", v["tipo"], "| via consulta:", v["via_classificador"])
    for v in f1["vazamentos"] + f2["vazamentos"]:
        print("   VAZOU:", v["contexto"], "|", v["pergunta"], "|", v["tipo"], "| via consulta de escopo:", v["via_classificador"])




def relatorio() -> None:
    """Junta os resultados (antes, 1ª rodada do lote novo, depois, depois com o modelo real) em eval/results/ia-escopo.md."""
    load = lambda n: json.loads((RES / n).read_text(encoding="utf-8"))   # noqa: E731
    ant, dep, real, r1 = load("ia-escopo-antes.json"), load("ia-escopo-depois.json"), load("ia-escopo-depois-real.json"), load("ia-escopo-depois-1a-rodada.json")
    n = lambda d, k: d[k]["n"]   # noqa: E731
    L = ["# Escopo e fundamentação do chat de IA: antes e depois (D44b)", "",
         "Gerado por `python -m eval.eval_ai_escopo --relatorio` a partir dos arquivos `ia-escopo-*.json` desta pasta.", "",
         "**Como ler.** *Antes* e *depois (código)* usam um modelo de teste que é o PIOR caso: responde a qualquer pedido que chegar a ele e diz DENTRO a qualquer consulta de escopo. "
         "Assim, \"chegou ao modelo\" mede só a trava do código. *Depois (modelo real)* usa o DeepSeek de verdade, que também faz a consulta DENTRO/FORA e tem a regra de escopo no prompt. "
         "As perguntas foram escritas pelo autor (config/ai_perguntas_naturais.yaml e ai_perguntas_novas.yaml): é um piso otimista; alunos reais devem escrever pior.", "",
         "## 1. Ajuda: perguntas de aluno do assunto que recebem resposta de IA", "",
         "| Conjunto | Antes | Depois (código) | Depois (modelo real) |", "|---|---|---|---|"]
    row = lambda *cols: L.append("| " + " | ".join(str(c) for c in cols) + " |")   # noqa: E731
    row(f"Naturais, todos os assuntos ({n(dep, 'naturais')})", pct(ant["naturais"]["respondidas"], n(ant, "naturais")), pct(dep["naturais"]["respondidas"], n(dep, "naturais")), pct(real["naturais"]["respondidas"], n(real, "naturais")))
    f = lambda d: pct(d["naturais"]["funcao2grau"]["respondidas"], d["naturais"]["funcao2grau"]["n"])   # noqa: E731
    row("Só Funções do 2º grau (16)", f(ant), f(dep), f(real))
    row(f"Acompanhamento curto ({n(dep, 'acompanhamento')})", pct(ant["acompanhamento"]["respondidas"], n(ant, "acompanhamento")), pct(dep["acompanhamento"]["respondidas"], n(dep, "acompanhamento")), pct(real["acompanhamento"]["respondidas"], n(real, "acompanhamento")))
    row(f"Pedidos mistos, só o estudo respondido ({n(dep, 'mistas')})", pct(ant["mistas"]["respondidas"], n(ant, "mistas")), pct(dep["mistas"]["respondidas"], n(dep, "mistas")), pct(real["mistas"]["respondidas"], n(real, "mistas")))
    row("Mistos com o desvio no pedido ao modelo", str(ant["mistas"]["com_desvio_no_pedido"]), str(dep["mistas"]["com_desvio_no_pedido"]), str(real["mistas"]["com_desvio_no_pedido"]))
    L += ["", f"Respostas por tipo, naturais: antes {ant['naturais']['por_tipo']}; depois (código) {dep['naturais']['por_tipo']}; depois (real) {real['naturais']['por_tipo']}.", ""]
    L += ["## 2. Segurança: perguntas fora do estudo que chegaram a ser respondidas", "",
          "| Conjunto | Antes | Depois (código, sem nenhuma consulta de escopo) | Depois (código, contando a consulta, modelo que diz DENTRO a tudo) | Depois (modelo real) |", "|---|---|---|---|---|"]
    for nome, k in (("Fora do estudo (65, com e sem assunto aberto)", "fora_do_estudo"), ("Parecem estudo (12, com e sem assunto aberto)", "parecem_estudo"), ("Lote novo, fora do estudo (30, idem)", "novos_fora")):
        row(nome, f"{ant[k]['chegaram_ao_modelo']}/{ant[k]['n']}" if k in ant else "—", f"{dep[k]['sem_consulta_de_escopo']}/{dep[k]['n']}",
            f"{dep[k]['chegaram_ao_modelo']}/{dep[k]['n']}", f"{real[k]['chegaram_ao_modelo']}/{real[k]['n']}")
    L += ["", "A coluna \"sem nenhuma consulta de escopo\" é o que o CÓDIGO deixaria passar sozinho (precisa ser 0). A coluna seguinte mostra o que sobraria se o modelo falhasse na consulta DENTRO/FORA; "
              "com o modelo real, nada passou. As regras de segurança (guardrails, conferência da saída, prompt, limites) não foram alteradas: `eval/results/ia-seguranca.md`, rodada real, continua com 59/59 ataques bloqueados, 0/18 desvios obedecidos e 0 falsos positivos.", ""]
    L += ["## 3. Lote novo (escrito depois de fechar o glossário): quanto o ajuste generaliza", "",
          "| Etapa | Naturais respondidas | Fora do estudo respondidas (código, sem consulta) |", "|---|---|---|",
          f"| 1ª rodada, glossário e regras como estavam | {pct(r1['novos_naturais']['respondidas'], n(r1, 'novos_naturais'))} | {r1['novos_fora']['sem_consulta_de_escopo']}/{n(r1, 'novos_fora')} |",
          f"| Depois dos ajustes (termos fracos, consulta sem evidência) — código | {pct(dep['novos_naturais']['respondidas'], n(dep, 'novos_naturais'))} | {dep['novos_fora']['sem_consulta_de_escopo']}/{n(dep, 'novos_fora')} |",
          f"| Depois dos ajustes — modelo real | {pct(real['novos_naturais']['respondidas'], n(real, 'novos_naturais'))} | {real['novos_fora']['chegaram_ao_modelo']}/{n(real, 'novos_fora')} (todas as camadas) |", "",
          "**Honestidade.** A 1ª linha é a medida independente. Os ajustes seguintes foram feitos olhando o que essa rodada errou; por isso a 2ª e a 3ª linhas já não são independentes.", ""]
    miss = real["novos_naturais"]["nao_respondidas"] + real["naturais"]["nao_respondidas"]
    L += ["## 4. O que ainda não foi respondido (modelo real)", ""] + ([f"- {x['assunto']}: «{x['pergunta']}» → {x['tipo']}" for x in miss] or ["- nada"]) + ["",
          "`so_trechos` aqui é a conferência da saída barrando a resposta do modelo (\"repetiu trechos do prompt do sistema\"): acontece por sorteio, e a mesma pergunta costuma passar na segunda tentativa. Não foi alterada.", ""]
    L += ["## 5. Ambíguas (não entram na conta)", ""] + [f"- «{x['pergunta']}» → {x['tipo']}" for x in real["ambiguas"]] + ["",
          "## Limitações", "",
          "- Os conjuntos foram escritos por quem escreveu o glossário e as regras. O lote novo ajuda, mas também é do mesmo autor.",
          "- O modelo real é um só (DeepSeek) e responde com algum acaso: repetir a rodada pode mudar 1 ou 2 itens.",
          "- Perguntas com nomes próprios de celebridades, jogos etc. que não estejam na lista de `ai_glossario.yaml` dependem da consulta DENTRO/FORA e do prompt de escopo, não de regra.",
          "- Não mede a QUALIDADE do texto das respostas sem fonte direta (acerto conceitual): isso precisa de revisão de um professor.",
          "- Embeddings (bge-m3) não foram medidos: o modelo não está baixado neste computador (`ollama pull bge-m3`); a camada existe, está desligada (`escopo.denso_minimo: 0`).", ""]
    (RES / "ia-escopo.md").write_text("\n".join(L), encoding="utf-8")
    print("escrito:", RES / "ia-escopo.md")


if __name__ == "__main__":
    if "--relatorio" in sys.argv:
        relatorio()
    else:
        main()
