// Chat de dúvidas do assunto (D37). Fala só com o próprio site (ia-perguntar.php etc.); nunca com o provedor de IA.
// O texto da resposta entra na página como TEXTO (textContent), nunca como HTML.
(() => {
  const raiz = document.getElementById('chat');
  if (!raiz) return;
  const $ = (id) => document.getElementById(id);
  const abrir = $('chat-abrir'), painel = $('chat-painel'), fechar = $('chat-fechar');
  const msgs = $('chat-msgs'), form = $('chat-form'), campo = $('chat-pergunta'), enviar = $('chat-enviar');
  const consent = $('chat-consent'), aceito = $('chat-aceito');
  let consentiu = raiz.dataset.consentiu === '1';

  const abrirPainel = (sim) => {
    painel.hidden = !sim;
    abrir.setAttribute('aria-expanded', sim ? 'true' : 'false');
    abrir.hidden = sim;
    if (sim) { if (msgs) msgs.scrollTop = msgs.scrollHeight; (campo || fechar).focus(); } else { abrir.focus(); }
    try { sessionStorage.setItem('chat-aberto', sim ? '1' : '0'); } catch { /* sem armazenamento: tudo bem */ }
  };
  abrir.addEventListener('click', () => abrirPainel(true));
  fechar.addEventListener('click', () => abrirPainel(false));
  painel.addEventListener('keydown', (e) => { if (e.key === 'Escape') abrirPainel(false); });
  try { if (sessionStorage.getItem('chat-aberto') === '1') abrirPainel(true); } catch { /* ignora */ }
  if (!form) return;

  const post = async (url, dados) => {
    const corpo = new URLSearchParams({ _csrf: raiz.dataset.csrf, ...dados });
    const r = await fetch(url, { method: 'POST', body: corpo, headers: { Accept: 'application/json' }, credentials: 'same-origin' });
    let j = null; try { j = await r.json(); } catch { /* resposta sem JSON */ }
    return { status: r.status, json: j };
  };
  const bolha = (classe, ...filhos) => { const d = document.createElement('div'); d.className = 'chat__msg ' + classe; d.append(...filhos); return d; };
  // Texto simples com **negrito** e listas "- item", montado com nós do DOM (nada de HTML vindo do modelo).
  const inline = (el, linha) => { linha.split(/\*\*(.+?)\*\*/g).forEach((parte, i) => { if (!parte) return; if (i % 2) { const s = document.createElement('strong'); s.textContent = parte; el.append(s); } else el.append(parte); }); };
  const paragrafos = (texto) => {
    const saida = []; let par = null, lista = null;
    const fecha = () => { par = null; lista = null; };
    String(texto).replace(/\r/g, '').split('\n').forEach((linha) => {
      if (!linha.trim()) return fecha();
      const item = linha.match(/^\s*[-•]\s+(.*)$/);
      if (item) { if (!lista) { par = null; lista = document.createElement('ul'); saida.push(lista); } const li = document.createElement('li'); inline(li, item[1]); lista.append(li); return; }
      if (lista) fecha();
      if (!par) { par = document.createElement('p'); saida.push(par); } else par.append(document.createElement('br'));
      inline(par, linha.trim());
    });
    return saida;
  };
  const rolar = () => { msgs.scrollTop = msgs.scrollHeight; };
  const vazio = $('chat-vazio');

  aceito?.addEventListener('change', async () => {
    const { json } = await post(raiz.dataset.urlConsentir, { aceito: aceito.checked ? '1' : '0' });
    consentiu = !!(json && json.consentiu);
    if (consentiu) consent.hidden = true;
  });

  const util = (el, id) => {
    el.querySelectorAll('[data-util]').forEach((b) => b.addEventListener('click', async () => {
      const { json } = await post(raiz.dataset.urlUtil, { mensagem_id: id, util: b.dataset.util });
      if (json && json.ok) el.querySelectorAll('[data-util]').forEach((x) => x.setAttribute('aria-pressed', x === b ? 'true' : 'false'));
    }));
  };
  msgs.querySelectorAll('.chat__msg--ia[data-mensagem]').forEach((m) => util(m, m.dataset.mensagem));

  const mostrarResposta = (j) => {
    // Perguntas de exemplo do assunto, quando o chat recusa ou não achou base: viram botões que preenchem o campo (o texto já traz a mesma linha).
    const sugestoes = Array.isArray(j.sugestoes) ? j.sugestoes.filter((s) => typeof s === 'string' && s.trim()).slice(0, 3) : [];
    let texto = String(j.resposta || j.erro || '');
    if (sugestoes.length) texto = texto.replace(/\n+Tente assim:[\s\S]*$/, '');
    const itens = [...paragrafos(texto)];
    if (sugestoes.length) {
      const s = document.createElement('p'); s.className = 'chat__sugestoes';
      const t = document.createElement('span'); t.textContent = 'Tente assim: '; s.append(t);
      sugestoes.forEach((q) => {
        const b = document.createElement('button'); b.type = 'button'; b.textContent = q;
        b.addEventListener('click', () => { campo.value = q; campo.focus(); });
        s.append(b, ' ');
      });
      itens.push(s);
    }
    if (j.tipo === 'esclarecer' && Array.isArray(j.opcoes)) {
      const l = document.createElement('p'); l.textContent = 'Assuntos possíveis: ' + j.opcoes.map((o) => o.nome).join('; ') + '. Abra a aula do assunto e pergunte de novo.'; itens.push(l);
    }
    if (j.rotulo) { const r = document.createElement('p'); r.className = 'chat__rotulo'; r.textContent = j.rotulo; itens.push(r); }
    if (typeof j.restantes === 'number' && j.restantes <= 5) {     // aviso só quando o limite diário de respostas com IA está perto
      const r = document.createElement('p'); r.className = 'chat__rotulo';
      r.textContent = j.restantes === 0 ? 'Esta foi a sua última resposta com IA por hoje.' : `Restam ${j.restantes} ${j.restantes === 1 ? 'resposta' : 'respostas'} com IA hoje.`;
      itens.push(r);
    }
    if (Array.isArray(j.fontes) && j.fontes.length) {
      const d = document.createElement('details'); d.className = 'chat__fontes';
      const s = document.createElement('summary'); s.textContent = `Fontes (${j.fontes.length})`; d.append(s);
      j.fontes.forEach((f) => { const p = document.createElement('p'); p.textContent = `[${f.n}] ${f.titulo} · ${f.fonte}`; d.append(p); });
      itens.push(d);
    }
    if (j.mensagem_id && j.origem !== 'trechos' && j.origem !== 'recusa') {
      const u = document.createElement('p'); u.className = 'chat__util';
      u.innerHTML = '<button type="button" data-util="1" aria-pressed="false">Ajudou</button> <button type="button" data-util="-1" aria-pressed="false">Não ajudou</button>';
      itens.push(u);
    }
    const el = bolha('chat__msg--ia', ...itens);
    if (j.mensagem_id) util(el, j.mensagem_id);
    return el;
  };

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const pergunta = campo.value.trim();
    if (pergunta.length < 3) return;
    vazio?.remove();
    const p = document.createElement('p'); p.textContent = pergunta;
    msgs.append(bolha('chat__msg--aluno', p));
    const espera = bolha('chat__msg--ia', Object.assign(document.createElement('p'), { textContent: 'Pensando…' }));
    msgs.append(espera); rolar();
    campo.value = ''; enviar.disabled = true;
    try {
      const { json } = await post(raiz.dataset.urlPerguntar, { aula_id: raiz.dataset.aula, pergunta });
      espera.remove();
      if (!json) msgs.append(bolha('chat__msg--ia', Object.assign(document.createElement('p'), { textContent: 'Não consegui falar com o chat agora. Tente de novo.' })));
      else if (!json.ok) msgs.append(bolha('chat__msg--ia', ...paragrafos(json.erro || 'Algo deu errado.')));
      else {
        msgs.append(mostrarResposta(json));
        if (json.precisa_consentimento && consent) consent.hidden = false;
      }
    } catch {
      espera.remove();
      msgs.append(bolha('chat__msg--ia', Object.assign(document.createElement('p'), { textContent: 'Sem conexão com o site. O vídeo e o texto de apoio continuam disponíveis.' })));
    }
    enviar.disabled = false; rolar(); campo.focus();
  });
  campo.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) form.requestSubmit(); });
})();
