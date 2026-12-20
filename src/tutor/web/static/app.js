// replaceChildren nativo escreve a palavra "null" quando recebe null; aqui nulos e falsos são ignorados.
const _replaceChildren = Element.prototype.replaceChildren;
Element.prototype.replaceChildren = function (...kids) {
  return _replaceChildren.apply(this, kids.flat().filter(k => k !== null && k !== undefined && k !== false));
};
const $ = (s, r = document) => r.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) n.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined) n.append(k.nodeType ? k : document.createTextNode(k));
  return n;
};
const api = async (url, opts) => {
  const r = await fetch(url, opts && { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(opts) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
};
let ia = {ativo: false};
fetch("/api/ia/estado").then(r => r.ok ? r.json() : {ativo: false}).then(j => { ia = j; }).catch(() => {});
const TIPOS = { revisao: "Revisão do caderno de erros", pratica: "Prática", explicacao: "Explicação" };
let startedAt = 0, current = null, answered = false;

function netStatus() {
  $("#net").textContent = navigator.onLine ? "" : "sem internet: tudo continua funcionando (vídeos ocultos)";
}
addEventListener("online", () => { netStatus(); if (current) render(current); });
addEventListener("offline", () => { netStatus(); if (current) render(current); });

const TABS = [["estudar", "Estudar"], ["plano", "Plano"], ["provao", "Provão"], ["redacao", "Redação"], ["buscar", "Buscar"], ["dominio", "Domínio"]];
// Áreas escolhidas para as questões (várias ao mesmo tempo; vazio = todas). Guardado só neste navegador.
let AREAS = [], SITE = null, areaSel = (() => { try { return new Set((localStorage.getItem("areas") ?? localStorage.getItem("area") ?? "").split(",").filter(Boolean)); } catch { return new Set(); } })();
const firstArea = () => [...areaSel][0] || "";
const areaNome = code => (AREAS.find(a => a.codigo === code) || {}).curto || code;
const saveAreas = () => { try { localStorage.setItem("areas", [...areaSel].join(",")); } catch { /* sem armazenamento: vale só nesta página */ } };

// Prática dirigida: o site de estudos abre o app com ?habilidades=MT-H3,MT-H4&n=5 (um assunto) ou ?areas=MT&areas=CN&n=10 (áreas escolhidas).
// `voltar` e `proxima` são só o CAMINHO de uma página do site (começa com "/"); o endereço completo vem do TUTOR_SITE_URL do servidor,
// então um link de fora não consegue mandar o aluno para outro site.
const params = new URLSearchParams(location.search);
const csv = k => params.getAll(k).flatMap(v => v.split(",")).map(s => s.trim()).filter(Boolean);
let foco = null;
const siteLink = path => (SITE && typeof path === "string" && /^\/(?!\/)[^\\\s]*$/.test(path)) ? new URL(path, SITE).href : null;
function iniciarFoco() {
  const hab = csv("habilidades").filter(h => /^[A-Z]{2}-H\d{1,2}$/.test(h)), ar = csv("areas").filter(a => AREAS.some(x => x.codigo === a));
  const n = parseInt(params.get("n") || "", 10);
  if (!hab.length && !(ar.length && n > 0)) {                       // só áreas, sem número: apenas marca as áreas no filtro
    if (ar.length) { areaSel = new Set(ar); saveAreas(); }
    return;
  }
  foco = {n: Math.min(Math.max(n || 5, 1), 50), feitas: 0, acertos: 0, hab, areas: ar, titulo: (params.get("titulo") || "").slice(0, 120),
          voltar: params.get("voltar"), proxima: params.get("proxima")};
}
function sairDaPratica() {
  foco = null; history.replaceState(null, "", location.pathname);
  renderAreaFilter(); next();
}
function renderFoco() {
  const box = $("#foco");
  if (!foco) { box.replaceChildren(); return; }
  const nomes = foco.areas.map(areaNome).join(", ");
  box.replaceChildren(el("div", {class: "card foco"},
    el("div", {class: "foco__topo"}, el("strong", {}, foco.titulo ? `Praticando: ${foco.titulo}` : `Praticando: ${nomes || "todas as áreas"}`),
      el("span", {class: "meta"}, `${Math.min(foco.feitas, foco.n)} de ${foco.n} questões respondidas`),
      el("button", {type: "button", class: "btn sec", onclick: sairDaPratica}, "Sair da prática")),
    el("div", {class: "bar", role: "progressbar", "aria-label": "Progresso da prática", "aria-valuemin": 0, "aria-valuemax": foco.n, "aria-valuenow": Math.min(foco.feitas, foco.n)},
      el("i", {style: `width:${Math.min(100, 100 * foco.feitas / foco.n)}%`}))));
}
function fimDaPratica() { return foco && foco.feitas >= foco.n; }
function maisQuestoes() { foco.feitas = 0; foco.acertos = 0; renderFoco(); next(); }
function mostrarResultado() {
  const pct = foco.feitas ? Math.round(100 * foco.acertos / foco.feitas) : 0;
  const voltar = siteLink(foco.voltar), proxima = siteLink(foco.proxima);
  const conselho = pct >= 80 ? "Muito bem! Você pode seguir para o próximo assunto." : pct >= 50 ? "Bom caminho. Reveja na aula o que errou e tente mais algumas." : "Vale rever a aula e o texto de apoio, e depois tentar de novo.";
  renderFoco();
  $("#passo").replaceChildren(el("div", {class: "card"}, el("h2", {}, "Prática concluída"),
    el("p", {}, `Você acertou ${foco.acertos} de ${foco.feitas} (${pct}%)${foco.titulo ? ` em «${foco.titulo}»` : ""}.`),
    el("p", {class: "meta"}, conselho),
    el("p", {class: "acoes"},
      voltar ? el("a", {class: "btn", href: voltar}, "Voltar à aula") : null,
      proxima ? el("a", {class: "btn sec", href: proxima}, "Ir para a próxima aula") : null,
      el("button", {type: "button", class: "btn sec", onclick: maisQuestoes}, `Mais ${foco.n} questões`),
      el("button", {type: "button", class: "btn sec", onclick: sairDaPratica}, "Escolher outras áreas"))));
}

function buildMenu(siteUrl) {
  const item = (label, attrs) => el("li", {}, el("a", attrs, label));
  for (const ul of [$("#menu-lateral"), $("#menu-movel")]) {
    const rows = [];
    if (siteUrl) rows.push(item("Página inicial", {href: siteUrl}), item("Aulas e vídeos", {href: siteUrl.replace(/\/?$/, "/") + "biblioteca.php"}),
      el("li", {class: "separador", "aria-hidden": "true"}));
    rows.push(...TABS.map(([id, label]) => item(label, {href: "#" + id, "data-tab": id})));
    ul.replaceChildren(...rows);
  }
  $("#rodape-site").replaceChildren(siteUrl ? el("a", {href: siteUrl}, "Voltar ao site de estudos") : null);
  document.querySelectorAll("a[data-tab]").forEach(a => a.addEventListener("click", e => { e.preventDefault(); tab(a.dataset.tab); }));
}
function tab(name) {
  document.querySelectorAll("a[data-tab]").forEach(a => { if (a.classList.contains("logo")) return; if (a.dataset.tab === name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  for (const [id] of TABS) $("#" + id).classList.toggle("hidden", id !== name);
  const d = document.querySelector(".menu-movel"); if (d) d.open = false;
  if (name === "plano") loadPlan(); if (name === "dominio") loadMastery(); if (name === "estudar") { renderAreaFilter(); loadSummary(); }
  if (name === "provao") loadExam(); if (name === "buscar") renderSearch(); if (name === "redacao") renderEssay();
}
function renderAreaFilter() {
  renderFoco();
  if (foco) { $("#filtro-area").replaceChildren(); return; }          // na prática dirigida o assunto já está escolhido
  const toggle = code => { if (code === "") areaSel = new Set(); else if (areaSel.has(code)) areaSel.delete(code); else areaSel.add(code); saveAreas(); renderAreaFilter(); next(); };
  $("#filtro-area").replaceChildren(el("div", {class: "filtro-area", role: "group", "aria-label": "Escolha as áreas das questões (pode marcar mais de uma)"},
    el("button", {type: "button", "aria-pressed": String(areaSel.size === 0), onclick: () => toggle("")}, "Todas as áreas"),
    ...AREAS.map(a => el("button", {type: "button", "aria-pressed": String(areaSel.has(a.codigo)), onclick: () => toggle(a.codigo)}, a.curto))));
}

function sourceBox(f) {
  return el("div", {class: "src"}, `Fonte: ${f.document}, ${f.locator} (${f.year}). Licença: ${f.license}. Acesso em ${f.accessed_at}.`);
}
function videoList(videos) {
  if (!videos || !videos.length) return null;
  if (!navigator.onLine) return el("p", {class: "meta"}, "Vídeos disponíveis, mas você está sem internet. Use a explicação e as questões.");
  return el("div", {}, el("h3", {}, "Vídeo para fixar"), ...videos.map(v =>
    el("p", {}, el("a", {href: v.url, target: "_blank", rel: "noopener noreferrer"}, v.titulo),
      ` (a partir de ${Math.floor(v.inicio_s/60)}:${String(v.inicio_s%60).padStart(2,"0")}) `, el("span", {class:"meta"}, `licença: ${v.licenca}`))));
}

// Com imagens: mostra o recorte. Sem imagens (demonstração pública, licença das provas em aberto): link para a prova no Inep.
function questionView(it, alt) {
  if (it.imagem) return el("img", {class: "q", src: it.imagem, alt});
  if (it.link_prova) return el("div", {class: "src"}, el("p", {}, el("strong", {}, `Enem ${it.ano}, questão ${it.numero} (${areaNome(it.area)})`)),
    el("p", {}, "Esta demonstração não exibe imagens de questões (a licença das provas ainda está em confirmação com o Inep). Abra a prova original no site do Inep, leia a questão e escolha a alternativa abaixo."),
    el("p", {}, el("a", {href: it.link_prova, target: "_blank", rel: "noopener noreferrer"}, "Abrir a prova original (PDF no site do Inep)")));
  return el("p", {}, "Imagem indisponível.");
}

function explBlocks(ex) {
  if (!ex) return null;
  const one = (titulo, b) => el("div", {class: "card"}, el("strong", {}, titulo), el("p", {}, b.texto), el("div", {class: "src"}, b.rotulo));
  return el("div", {}, one(`Por que a ${ex.correta.alternativa} está certa`, ex.correta), ex.marcada ? one(`Por que a ${ex.marcada.alternativa} está errada`, ex.marcada) : null);
}

async function loadSummary() {
  const h = await api("/api/hoje");
  $("#demo").classList.toggle("hidden", !h.demo);
  $("#demo").textContent = h.sem_imagens ? "modo demonstração · sem imagens de questões" : "modo demonstração";
  const feitas = h.revisoes + h.pratica;
  $("#resumo").replaceChildren(
    el("div", {class: "meta"}, `Hoje: ${feitas} de ${h.meta_questoes} questões · ${h.revisoes_vencidas} revisões vencidas (${h.revisoes_restantes_hoje} cabem hoje) · ${h.habilidades_dominadas} de ${h.habilidades} habilidades dominadas`),
    el("div", {class: "bar", role: "progressbar", "aria-valuemin": 0, "aria-valuemax": h.meta_questoes, "aria-valuenow": Math.min(feitas, h.meta_questoes)},
      el("i", {style: `width:${Math.min(100, 100 * feitas / h.meta_questoes)}%`})),
    h.demo ? el("p", {}, el("button", {class: "btn sec", onclick: async () => { await api("/api/reiniciar", {}); await next(); }}, "Reiniciar demonstração")) : null);
}

async function next() {
  await loadSummary();
  const q = new URLSearchParams();
  const ars = foco ? foco.areas : [...areaSel];
  if (ars.length) q.set("areas", ars.join(","));
  if (foco && foco.hab.length) q.set("habilidades", foco.hab.join(","));
  current = await api("/api/proximo" + (q.toString() ? "?" + q : ""));
  render(current);
}

function render(step) {
  const box = $("#passo"); answered = false;
  if (step.tipo === "fim") {
    const voltar = foco && siteLink(foco.voltar), proxima = foco && siteLink(foco.proxima);
    if (foco) {
      box.replaceChildren(el("div", {class: "card"}, el("h2", {}, "Não há questões para este assunto"),
        el("p", {}, step.motivo === "sem_habilidades" ? "O banco de questões não tem habilidades ligadas a este assunto." : "O banco não tem questões deste assunto para você agora."),
        el("p", {class: "acoes"}, voltar ? el("a", {class: "btn", href: voltar}, "Voltar à aula") : null, proxima ? el("a", {class: "btn sec", href: proxima}, "Ir para a próxima aula") : null,
          el("button", {type: "button", class: "btn sec", onclick: sairDaPratica}, "Praticar por área"))));
      return;
    }
    box.replaceChildren(el("div", {class: "card"}, el("h2", {}, "Acabaram as questões disponíveis"),
      el("p", {}, areaSel.size ? "Você respondeu tudo o que o banco tem das áreas escolhidas para as habilidades liberadas. Marque outra área acima ou volte amanhã para as revisões."
        : "Você respondeu tudo o que o banco tem para as habilidades liberadas. Volte amanhã para as revisões.")));
    return;
  }
  const h = step.habilidade;
  const head = el("div", {class: "meta"}, el("span", {class: "tag"}, TIPOS[step.tipo]), `${h.area}-${h.codigo}: ${h.descricao}`);
  if (step.tipo === "explicacao") {
    box.replaceChildren(el("div", {class: "card"}, head,
      el("h2", {}, `Habilidade ${h.codigo}`), el("p", {}, h.descricao), sourceBox(step.fonte), videoList(step.videos),
      el("p", {}, el("button", {class: "btn", onclick: async () => { await api("/api/continuar", {}); await next(); }}, "Entendi, ir para as questões"))));
    return;
  }
  const it = step.item;
  const repetida = step.repeticao ? el("p", {class: "meta"}, "Você já respondeu esta questão antes: é uma revisão do assunto.") : null;
  const buttons = [..."ABCDE"].map(L => el("button", {"data-l": L, "aria-label": `Alternativa ${L}`, onclick: () => send(L)}, L));
  box.replaceChildren(el("div", {class: "card"}, head,
    el("p", {class: "meta"}, `Enem ${it.ano}, questão ${it.numero} · ${areaNome(it.area)}`), repetida,
    questionView(it, `Enunciado e alternativas da questão ${it.numero} do Enem ${it.ano}`),
    el("div", {class: "alts", id: "alts"}, ...buttons),
    el("p", {class: "meta"}, "Atalho: teclas ", el("kbd", {}, "A"), " a ", el("kbd", {}, "E")),
    el("div", {id: "fb"})));
  startedAt = performance.now();
}

function aiBlock(fb) {
  if (!ia.ativo || fb.correta) return null;
  const out = el("div", {id: "ia-out", "aria-live": "polite"});
  const ok = el("input", {type: "checkbox", id: "ia-ok"});
  const btn = el("button", {class: "btn", type: "button", onclick: async () => {
    btn.disabled = true; out.replaceChildren(el("p", {class: "meta"}, "Pensando…"));
    try {
      const r = await api("/api/ia/explicar", {item_id: fb.item_id, marcada: fb.marcada, consentimento: ok.checked});
      out.replaceChildren(el("p", {class: "meta"}, r.rotulo + (r.assunto ? ` · assunto: ${r.assunto.nome}` : "")),
        ...r.resposta.split(/\n{2,}/).map(p => el("p", {}, p)),
        r.fontes && r.fontes.length ? el("details", {}, el("summary", {}, `Fontes usadas (${r.fontes.length})`),
          ...r.fontes.map(f => el("p", {class: "meta"}, `[${f.n}] ${f.titulo} · ${f.fonte}`))) : null,
        r.precisa_consentimento ? el("p", {class: "meta"}, "Marque a caixa acima para gerar a explicação com IA.") : null);
    } catch (e) { out.replaceChildren(el("p", {class: "meta"}, e.message)); }
    btn.disabled = false;
  }}, "Explicar meu erro com IA");
  return el("div", {class: "card"}, el("h4", {}, "Entender o erro"),
    el("p", {}, el("label", {}, ok, ` Aceito enviar o enunciado desta questão ao provedor de IA (${ia.provedor}) para gerar a explicação.`)),
    el("p", {}, btn), out,
    el("p", {class: "meta"}, "A explicação é gerada por IA, conferida só contra o gabarito oficial, e não foi revisada por um professor."));
}

async function send(L) {
  if (answered) return; answered = true;
  const it = current.item;
  document.querySelectorAll("#alts button").forEach(b => b.disabled = true);
  try {
    const fb = await api("/api/responder", {item_id: it.id, marcada: L, tempo_s: Math.round((performance.now() - startedAt) / 100) / 10});
    document.querySelector(`#alts [data-l="${fb.gabarito}"]`).classList.add("ok");
    if (!fb.correta) document.querySelector(`#alts [data-l="${L}"]`).classList.add("bad");
    const pct = fb.distribuicao_pct;
    const dist = pct ? el("div", {class: "stats"},
      el("h4", {}, "Quem fez esta prova no Enem marcou" + (fb.taxa_acerto_nacional ? ` (acerto nacional: ${Math.round(fb.taxa_acerto_nacional * 100)}%)` : "")),
      ...["A", "B", "C", "D", "E", "BRANCO"].filter(k => k in pct).map(k => el("div", {class: "st-row" + (k === fb.gabarito ? " right" : "") + (k === fb.marcada ? " mine" : "")},
        el("strong", {title: k === "BRANCO" ? "em branco ou dupla marcação" : ""}, k === "BRANCO" ? "—" : k),
        el("div", {class: "bar", role: "img", "aria-label": `${k}: ${pct[k]}%`}, el("i", {style: `width:${Math.max(1, pct[k])}%`})), el("span", {}, `${pct[k]}%`))),
      el("p", {class: "meta", style: "margin:.2rem 0 0"}, "Verde: gabarito. ◂: a sua resposta. \"—\": em branco ou dupla marcação.")) : null;
    if (foco) { foco.feitas++; if (fb.correta) foco.acertos++; renderFoco(); }
    $("#fb").replaceChildren(
      el("div", {class: "result " + (fb.correta ? "ok" : "bad"), role: "status"}, fb.correta ? `Correto! O gabarito é ${fb.gabarito}.` : `Você marcou ${fb.marcada}; o gabarito é ${fb.gabarito}.`),
      el("p", {}, `Habilidade avaliada: ${fb.habilidade.area}-${fb.habilidade.codigo}. ${fb.habilidade.descricao}`),
      sourceBox(fb.habilidade.fonte), dist, explBlocks(fb.explicacoes), aiBlock(fb), videoList(fb.videos),
      el("p", {class: "meta"}, `Seu domínio estimado nesta habilidade: ${Math.round(fb.dominio * 100)}%`),
      el("p", {}, el("button", {class: "btn", id: "go", onclick: fimDaPratica() ? mostrarResultado : next}, fimDaPratica() ? "Ver o resultado" : "Próxima")));
    $("#go").focus();
  } catch (e) {
    answered = false; document.querySelectorAll("#alts button").forEach(b => b.disabled = false);
    $("#fb").replaceChildren(el("div", {class: "result bad"}, "Erro: " + e.message));
  }
}
addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const L = e.key.toUpperCase();
  if ("ABCDE".includes(L) && L.length === 1 && $("#alts") && !answered && !$("#estudar").classList.contains("hidden")) send(L);
});

async function loadPlan() {
  const p = await api("/api/plano");
  const chip = (cls, text) => el("span", {class: "chip " + cls}, text);
  const rows = p.dias.map(d => {
    const bySkill = new Map();
    for (const e of d.entradas) {
      const r = bySkill.get(e.skill) || {skill: e.skill, descricao: e.descricao, chips: []};
      r.chips.push(e.tipo === "explicacao" ? chip("exp", `explicação ${e.duracao_min} min`)
        : chip("", `${{reforco: "reforço", pratica: "prática"}[e.tipo]} ${e.quantidade} q`));
      bySkill.set(e.skill, r);
    }
    return el("div", {class: "card"},
      el("h3", {style: "margin:.1rem 0 .4rem"}, new Date(d.data + "T12:00").toLocaleDateString("pt-BR", {weekday: "long", day: "2-digit", month: "2-digit"}),
        el("span", {class: "meta", style: "font-weight:400"}, ` · ${d.questoes} questões · ~${d.minutos} min`)),
      d.n_revisoes ? el("div", {class: "plan-row"}, el("div", {class: "plan-main"}, el("strong", {}, "Revisão"), el("span", {class: "meta"}, "caderno de erros")),
        el("div", {class: "plan-chips"}, chip("", `${d.n_revisoes} q`))) : null,
      ...[...bySkill.values()].map(r => el("div", {class: "plan-row"},
        el("div", {class: "plan-main"}, el("strong", {}, r.skill), el("span", {class: "meta"}, r.descricao)),
        el("div", {class: "plan-chips"}, ...r.chips))));
  });
  $("#plano").replaceChildren(
    el("p", {class: "meta"}, "O plano se recalcula a partir do seu desempenho. Habilidades mais fracas recebem mais questões; revisões têm teto diário para não engolir o conteúdo novo."),
    p.adiadas ? el("p", {class: "result bad"}, `${p.adiadas} revisões vencidas passaram do teto e entram nos próximos planos.`) : null,
    el("p", {}, el("button", {class: "btn sec", onclick: async () => { await api("/api/replanejar", {amanha: false}); loadPlan(); }}, "Gravar e recalcular o plano")), ...rows);
}

// ------------------------------------------------------------------ redação
async function renderEssay() {
  if ($("#r-texto")) { refreshAI(); return; }
  const crit = await api("/api/redacao/criterios");
  const area = (id, label, rows) => el("label", {for: id, style: "display:block;font-weight:600;margin-top:.6rem"}, label,
    el("textarea", {id, rows, style: "display:block;width:100%;padding:.6rem;font:inherit;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)"}));
  const layer1 = el("div", {id: "r-analise", "aria-live": "polite"});
  const analyze = async () => {
    try {
      const r = await api("/api/redacao/analisar", {texto: $("#r-texto").value, motivadores: $("#r-mot").value});
      layer1.replaceChildren(el("p", {}, `Linhas estimadas: ${r.linhas_total} · com cópia: ${r.linhas_com_copia} · próprias: ${r.linhas_proprias} · palavras copiadas: ${r.palavras_copiadas} de ${r.palavras}`),
        ...r.alertas.map(a => el("p", {class: "result bad"}, a)),
        r.trechos_copiados.length ? el("div", {}, el("strong", {}, "Trechos copiados:"), ...r.trechos_copiados.map(t => el("p", {class: "meta"}, "“" + t + "”"))) : null,
        el("p", {class: "meta"}, r.aviso));
    } catch (e) { layer1.replaceChildren(el("p", {class: "result bad"}, e.message)); }
  };
  const fields = crit.competencias.map(c => {
    const sel = el("span", {class: "sel"}, "");
    const box = el("details", {class: "comp", onchange: ev => { if (ev.target.name === "c" + c.numero) sel.textContent = `· nível ${ev.target.value}`; }},
      el("summary", {}, `Competência ${c.numero}: ${c.titulo}`, sel),
      el("details", {}, el("summary", {class: "meta"}, "Pontos de atenção (Cartilha do Participante)"),
        ...(crit.orientacoes.competencias[c.numero] || []).map(p => el("p", {class: "meta"}, p.texto + ` (PDF p. ${p.pagina_pdf})`))),
      ...c.niveis.map(n => el("label", {class: "opt"}, el("input", {type: "radio", name: "c" + c.numero, value: n.pontos}), el("span", {}, el("b", {}, `${n.pontos} pontos`), n.texto))));
    return box;
  });
  const o = crit.orientacoes;
  const zeroCount = el("span", {class: "sel"}, "");
  const zeroBox = el("details", {class: "comp", onchange: () => { const n = document.querySelectorAll("input[name=zero]:checked").length; zeroCount.textContent = n ? `· ${n} marcada(s)` : ""; }},
    el("summary", {}, "Situações de nota zero (Cartilha do Inep): alguma se aplica ao seu texto?", zeroCount),
    ...o.situacoes_nota_zero.map(z => el("label", {class: "opt"}, el("input", {type: "checkbox", name: "zero", value: z.numero}), el("span", {}, `${z.numero}. ${z.texto}`))),
    el("label", {style: "display:block;padding:.4rem 0"}, el("input", {type: "checkbox", id: "r-tang"}), " Meu texto tangencia o tema (trata só do assunto mais amplo). ",
      el("span", {class: "meta"}, o.regra_tangenciamento)));
  const selfOut = el("div", {"aria-live": "polite"});
  const selfAssess = async () => {
    const niveis = {};
    for (const c of crit.competencias) { const v = document.querySelector(`input[name=c${c.numero}]:checked`); if (v) niveis[c.numero] = +v.value; }
    try {
      const zeros = [...document.querySelectorAll("input[name=zero]:checked")].map(x => +x.value);
      const r = await api("/api/redacao/autoavaliar", {texto: $("#r-texto").value, motivadores: $("#r-mot").value, niveis, situacoes_zero: zeros, tangencia: $("#r-tang").checked});
      selfOut.replaceChildren(el("p", {class: "result ok"}, `Sua autoavaliação: ${r.total} de 1000 pontos.`),
        ...r.ajustes.map(a => el("p", {class: "result bad"}, a)), r.aviso_zero ? el("p", {class: "result bad"}, r.aviso_zero) : null, el("p", {class: "meta"}, "É a sua leitura dos critérios oficiais, não a nota do Inep. A banca tira a média de dois avaliadores."));
    } catch (e) { selfOut.replaceChildren(el("p", {class: "result bad"}, e.message.includes("cinco") ? "Marque o nível das cinco competências." : e.message)); }
  };
  const aiBox = el("div", {id: "r-ia"});
  $("#redacao").replaceChildren(
    el("div", {class: "card"}, el("h2", {}, "Redação"),
      el("p", {class: "meta"}, `Critérios: ${crit.fonte.document}. ${crit.fonte.license}.`),
      area("r-texto", "Seu texto", 14),
      el("details", {}, el("summary", {}, "Textos motivadores (opcional: cole para detectar cópia)"), area("r-mot", "Textos motivadores da proposta", 6)),
      el("p", {}, el("button", {class: "btn", onclick: analyze}, "Analisar linhas e cópia")), layer1,
      el("p", {class: "meta"}, "O texto fica só no seu computador (no modo demonstração nada é salvo).")),
    el("div", {class: "card"}, el("h3", {}, "Autoavaliação com os critérios oficiais"), ...fields, zeroBox,
      el("p", {}, el("button", {class: "btn", onclick: selfAssess}, "Calcular minha nota")), selfOut),
    el("div", {class: "card"}, el("h3", {}, "Correção por IA (opcional)"),
      el("p", {class: "result bad"}, "Nota estimada por IA, não é a nota do Inep; leve a redação a um professor."), aiBox));
  refreshAI();
}

async function refreshAI() {
  const box = $("#r-ia"); if (!box) return;
  const st = await api("/api/redacao/ia/estado");
  if (!st.disponivel) { box.replaceChildren(el("p", {class: "meta"}, st.motivo)); return; }
  const consent = el("input", {type: "checkbox", id: "r-consent"});
  const out = el("div", {"aria-live": "polite"});
  const run = async () => {
    out.replaceChildren(el("p", {}, "Duas leituras independentes em andamento…"));
    try {
      const r = await api("/api/redacao/ia", {texto: $("#r-texto").value, motivadores: $("#r-mot").value, consentimento: consent.checked});
      const n = r.nota;
      out.replaceChildren(el("p", {class: "result bad"}, r.aviso),
        ...(r.situacoes_nota_zero || []).map(z => el("p", {class: "result bad"}, `Possível situação de nota zero (${z.numero}): ${z.situacao} Apontada em ${z.leituras} de 2 leituras. ${z.motivos.join(" ")} ${z.trechos.map(t => "“" + t + "”").join(" ")} ${z.aviso}`)),
        r.tangencia_tema ? el("p", {class: "result bad"}, `A IA apontou tangenciamento ao tema em ${r.tangencia_tema} de 2 leituras: pela Cartilha, as Competências 2, 3 e 5 não passam de 40 pontos.`) : null,
        n ? el("div", {}, el("p", {}, el("strong", {class: "timer"}, `${Math.round(n.total)} de 1000`), n.faixa ? ` (faixa ${n.faixa[0]} a ${n.faixa[1]}, confiança baixa)` : ` (leituras: ${n.totais_das_leituras.join(" e ")})`),
          n.aviso_divergencia ? el("p", {class: "result bad"}, n.aviso_divergencia) : null,
          el("p", {class: "meta"}, Object.entries(n.competencias).map(([k, v]) => `C${k}: ${v}`).join(" · "))) : el("p", {class: "result bad"}, r.aviso_validacao),
        ...Object.entries(r.feedback).map(([k, f]) => el("div", {class: "card"}, el("strong", {}, `Competência ${k}`),
          el("p", {}, f.justificativa[0]), f.pontos_fortes[0] ? el("p", {}, "Bem feito: " + f.pontos_fortes[0]) : null,
          ...[...new Set(f.trechos_com_desvios.flat())].map(t => el("p", {class: "meta"}, "Possível desvio: “" + t + "”")), f.dicas[0] ? el("p", {}, "Dica: " + f.dicas[0]) : null)));
    } catch (e) { out.replaceChildren(el("p", {class: "result bad"}, e.message)); }
  };
  box.replaceChildren(
    el("p", {class: "meta"}, `Provedor: ${st.provedor} (${st.tipo === "api" ? "API externa" : "local"}) · ${st.validado ? "validado para nota" : "NÃO validado: só feedback, sem nota"}.`),
    st.envia_texto_para_fora ? el("label", {style: "display:block;margin:.4rem 0"}, consent, " Concordo em enviar o texto desta redação ao provedor acima (ele sai do meu computador).") : null,
    el("p", {}, el("button", {class: "btn", onclick: run}, "Pedir a leitura por IA")), out);
}

// ------------------------------------------------------------------ busca
function renderSearch() {
  if ($("#q")) return;
  const out = el("div", {id: "resultados", "aria-live": "polite"});
  const go = async e => {
    e.preventDefault();
    const r = await api("/api/buscar?q=" + encodeURIComponent($("#q").value));
    out.replaceChildren(r.mensagem ? el("p", {class: "result bad"}, r.mensagem) : null, ...r.resultados.map(x =>
      el("div", {class: "card"}, el("strong", {}, x.titulo), " ", el("span", {class: "tag"}, x.rotulo), el("p", {}, x.trecho), x.fonte ? sourceBox(x.fonte) : null)));
  };
  $("#buscar").replaceChildren(el("div", {class: "card"}, el("h2", {}, "Buscar nas fontes"),
    el("p", {class: "meta"}, "Procura no texto da Matriz, nas explicações e nas questões. Só responde com trecho e fonte; sem base, ele recusa."),
    el("form", {onsubmit: go}, el("input", {id: "q", type: "search", "aria-label": "O que você quer encontrar", placeholder: "ex.: porcentagem, números racionais",
      style: "width:70%;padding:.55rem;font:inherit;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)"}), " ",
      el("button", {class: "btn", type: "submit"}, "Buscar"))), out);
}

// ------------------------------------------------------------------ provão
let exam = null, examIdx = 0, tick = null, left = 0;
const fmt = s => `${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

let examArea = (() => { try { return localStorage.getItem("area-provao") || ""; } catch { return ""; } })();
async function loadExam() {
  clearInterval(tick);
  if (!AREAS.some(a => a.codigo === examArea)) examArea = (AREAS.find(a => a.codigo === firstArea()) || AREAS.find(a => a.codigo === "MT") || AREAS[0] || {}).codigo || "MT";
  const st = await api("/api/provao/estado?area=" + examArea);
  if (st.aberto) { exam = st.aberto; examIdx = Math.max(0, exam.itens.findIndex(i => !i.marcada)); left = exam.segundos_restantes; return renderExam(); }
  const pr = st.prontidao;
  const yearSel = el("select", {id: "ano", "aria-label": "Ano da prova oficial"}, ...st.anos.map(a => el("option", {value: a}, a)));
  const areaSelect = el("select", {id: "area-provao", class: "compacto", "aria-label": "Área do provão", onchange: e => { examArea = e.target.value; try { localStorage.setItem("area-provao", examArea); } catch { /* ok */ } loadExam(); }},
    ...AREAS.map(a => el("option", Object.assign({value: a.codigo}, a.codigo === examArea ? {selected: ""} : {}), a.curto)));
  const start = (modo, ano) => async () => { try { exam = await api("/api/provao/iniciar", {modo, ano, area: examArea}); examIdx = 0; left = exam.segundos_restantes; renderExam(); } catch (e) { alert(e.message); } };
  const mpq = st.minutos_por_questao;
  $("#provao").replaceChildren(
    el("div", {class: "card"}, el("h2", {}, "Provão de ", areaSelect),
      el("p", {}, pr.pronto ? el("strong", {}, "Você está pronto para um provão: ") : el("strong", {}, "Ainda não é a hora recomendada: "),
        pr.pronto ? `cobertura de ${Math.round(pr.cobertura * 100)}% das habilidades e desempenho estável.` : pr.motivos.join("; ") + ". Mas você pode fazer quando quiser."),
      el("p", {class: "meta"}, `Tempo proporcional ao Edital do Enem 2023 (2º dia: 5 h para 90 questões): ${mpq.toFixed(2)} min por questão. O provão é de uma área por vez; não é um dia inteiro de Enem (o 1º dia tem Linguagens, Humanas e redação; o 2º, Natureza e Matemática). A nota é a porcentagem de acertos (a nota TRI do Inep não é reproduzível).`),
      el("p", {}, el("button", {class: "btn sec", onclick: start("diagnostico")}, `Mini-diagnóstico (${st.questoes_diagnostico} questões)`), " ",
        el("button", {class: "btn", onclick: start("montado")}, `Provão montado (${st.questoes_montado} questões, só inéditas)`)),
      el("p", {}, "Prova oficial de ", yearSel, " ", el("button", {class: "btn sec", onclick: () => start("oficial", +$("#ano").value)()}, "Fazer a prova oficial"))),
    st.historico.length ? el("div", {class: "card"}, el("h3", {}, "Provões anteriores"), el("table", {}, el("tbody", {}, ...st.historico.slice().reverse().map(h =>
      el("tr", {}, el("td", {}, h.data), el("td", {}, areaNome(h.area)), el("td", {}, {oficial: "Oficial " + h.ano, montado: "Montado", diagnostico: "Diagnóstico"}[h.modo]), el("td", {}, `${h.nota_pct}% de ${h.questoes}`),
        el("td", {}, el("button", {class: "btn sec", onclick: async () => showReport(await api("/api/provao/relatorio/" + h.id))}, "Relatório"))))))) : null);
}

function renderExam() {
  const it = exam.itens[examIdx];
  const done = exam.itens.filter(i => i.marcada).length;
  clearInterval(tick);
  tick = setInterval(() => { left = Math.max(0, left - 1); const t = $("#timer"); if (t) t.textContent = fmt(left); if (left === 0) { clearInterval(tick); finishExam(true); } }, 1000);
  const alts = [..."ABCDE"].map(L => el("button", {class: it.marcada === L ? "sel" : "", "aria-pressed": it.marcada === L, onclick: () => mark(L)}, L));
  $("#provao").replaceChildren(el("div", {class: "card"},
    el("div", {style: "display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap"},
      el("span", {class: "meta"}, `${{oficial: "Prova oficial " + exam.ano, montado: "Provão montado", diagnostico: "Mini-diagnóstico"}[exam.modo]} de ${areaNome(exam.area)} · ${done} de ${exam.itens.length} marcadas`),
      el("span", {class: "timer", id: "timer", role: "timer"}, fmt(left))),
    el("div", {class: "grid"}, ...exam.itens.map((q, k) => el("button", {class: (q.marcada ? "done " : "") + (k === examIdx ? "cur" : ""), "aria-label": `Questão ${k + 1}`, onclick: () => { examIdx = k; renderExam(); }}, k + 1))),
    exam.repetidas ? el("p", {class: "result bad"}, `Atenção: ${exam.repetidas} questões deste provão você já viu (acabaram as inéditas).`) : null,
    el("h3", {}, `Questão ${examIdx + 1} de ${exam.itens.length}`),
    questionView(it, `Questão ${examIdx + 1} do provão`),
    el("div", {class: "alts"}, ...alts),
    el("div", {class: "row"},
      el("button", {class: "btn sec", disabled: examIdx === 0 ? "" : null, onclick: () => { examIdx--; renderExam(); }}, "Anterior"),
      el("button", {class: "btn sec", disabled: examIdx === exam.itens.length - 1 ? "" : null, onclick: () => { examIdx++; renderExam(); }}, "Próxima"),
      el("span", {class: "grow"}),
      el("button", {class: "btn danger", onclick: () => confirm(`Encerrar o provão? ${exam.itens.length - done} questões em branco.`) && finishExam(false)}, "Encerrar e ver relatório"))));
}

async function mark(L) {
  const it = exam.itens[examIdx], nova = it.marcada === L ? null : L;
  try { await api("/api/provao/marcar", {item_id: it.item_id, marcada: nova}); it.marcada = nova; renderExam(); }
  catch (e) { alert(e.message); if (/esgotado/.test(e.message)) finishExam(true); }
}

async function finishExam(auto) {
  clearInterval(tick);
  const rep = await api("/api/provao/encerrar", {});
  exam = null; showReport(rep, auto);
}

function showReport(r, auto) {
  $("#provao").replaceChildren(el("div", {class: "card"}, el("h2", {}, "Relatório do provão"),
    auto ? el("p", {class: "result bad"}, "O tempo acabou; o provão foi encerrado automaticamente.") : null,
    el("p", {}, el("strong", {class: "timer"}, `${r.nota_pct}%`), ` · ${r.acertos} acertos em ${r.questoes} (${r.em_branco} em branco) · ${r.duracao_min} min`),
    el("p", {class: "meta"}, r.taxa_nacional !== null ? `Taxa de acerto nacional nestas questões: ${Math.round(r.taxa_nacional * 100)}%.` : r.taxa_nacional_nota),
    el("p", {class: "meta"}, r.nota_tri),
    el("h3", {}, "Onde melhorar"),
    el("table", {}, el("thead", {}, el("tr", {}, ...["Habilidade", "Acertos", "Domínio antes → depois"].map(h => el("th", {}, h)))),
      el("tbody", {}, ...r.por_habilidade.map(s => el("tr", {title: s.descricao}, el("td", {}, `${s.skill}: ${s.descricao.slice(0, 60)}${s.descricao.length > 60 ? "…" : ""}`),
        el("td", {}, `${s.acertos}/${s.questoes}`), el("td", {}, `${Math.round(s.dominio_antes * 100)}% → ${Math.round(s.dominio_depois * 100)}%`))))),
    r.agenda_replanejada ? el("p", {class: "meta"}, "A agenda foi replanejada com este resultado; os erros entraram no caderno de revisão.") : null,
    el("p", {}, el("button", {class: "btn", onclick: loadExam}, "Voltar"))));
}

async function loadMastery() {
  const list = await api("/api/dominio");
  const cls = {explicar: "low", reforcar: "", avancar: "high"};
  const row = s => el("div", {class: "skill", title: s.descricao}, el("strong", {}, s.codigo),
    el("div", {}, el("div", {class: "meta"}, s.descricao.length > 90 ? s.descricao.slice(0, 90) + "…" : s.descricao),
      el("div", {class: "bar " + (cls[s.estagio] || "")}, el("i", {style: `width:${Math.max(2, Math.round(s.dominio * 100))}%`}))),
    el("span", {}, Math.round(s.dominio * 100) + "%"));
  const groups = AREAS.map(a => {
    const items = list.filter(s => s.area === a.codigo);
    if (!items.length) return null;
    const avg = Math.round(100 * items.reduce((t, s) => t + s.dominio, 0) / items.length);
    return el("details", {class: "comp area-grupo", open: a.codigo === (firstArea() || "MT") ? "" : null},
      el("summary", {}, a.nome, el("span", {class: "sel"}, `${items.length} habilidades · domínio médio ${avg}%`)), ...items.map(row));
  });
  $("#dominio").replaceChildren(el("div", {class: "card"}, el("h2", {}, "Domínio por habilidade"),
    el("p", {class: "meta"}, "Domínio estimado por habilidade da Matriz de Referência, por área (o menor entre o BKT e o Elo). Habilidades de uma área só aparecem depois da primeira questão dela."),
    el("div", {class: "legend"},
      el("span", {}, el("i", {style: "background:var(--aviso-700)"}), "precisa de explicação"), el("span", {}, el("i", {style: "background:var(--marca-600)"}), "em reforço"),
      el("span", {}, el("i", {style: "background:var(--sucesso-600)"}), "dominada")),
    ...groups));
}

(async () => {
  try {
    const r = await api("/api/areas");
    AREAS = r.areas;
    SITE = r.site_url || null;
    areaSel = new Set([...areaSel].filter(c => AREAS.some(a => a.codigo === c)));
    iniciarFoco();
    buildMenu(r.site_url);
  } catch { buildMenu(null); }
  tab("estudar");
  netStatus(); next();
})();
