// Captura telas da área administrativa (que exige login) usando o Chromium headless já instalado.
// Roda SOMENTE contra localhost. Sem dependências (usa fetch e WebSocket nativos do Node 22+).
//
//   BASE=http://localhost:8001 ADMIN_SENHA=... CHROME="C:/.../chrome-headless-shell.exe" \
//   PERFIL=C:/pasta/temporaria SAIDA=C:/pasta/capturas node testes/capturar-admin.mjs
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';

const BASE = process.env.BASE ?? '';
const SENHA = process.env.ADMIN_SENHA ?? '';
const EMAIL = process.env.ADMIN_EMAIL ?? 'admin@tutor.local';
const CHROME = process.env.CHROME ?? '';
const PERFIL = process.env.PERFIL ?? '';
const SAIDA = process.env.SAIDA ?? '';
const PORTA = 9333;
if (!/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(BASE)) { console.error('BASE precisa ser localhost.'); process.exit(2); }
if (!SENHA || !CHROME || !PERFIL || !SAIDA) { console.error('Defina ADMIN_SENHA, CHROME, PERFIL e SAIDA.'); process.exit(2); }
mkdirSync(SAIDA, { recursive: true });

const dormir = (ms) => new Promise((r) => setTimeout(r, ms));

// 1) Login por HTTP para obter o cookie de sessão.
async function entrar() {
  let r = await fetch(`${BASE}/admin/login.php`);
  const html = await r.text();
  const csrf = /name="_csrf" value="([^"]+)"/.exec(html)?.[1];
  const cookie = r.headers.getSetCookie().map((c) => c.split(';')[0]).join('; ');
  r = await fetch(`${BASE}/admin/login.php`, {
    method: 'POST', redirect: 'manual',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded', Cookie: cookie },
    body: new URLSearchParams({ _csrf: csrf, email: EMAIL, senha: SENHA }),
  });
  const nova = r.headers.getSetCookie().map((c) => c.split(';')[0]).find((c) => c.startsWith('tutor_sessao='));
  if (r.status !== 303 || !nova) throw new Error('Login falhou (status ' + r.status + ')');
  return nova.split('=')[1];
}

// 2) Chromium headless com depuração só em 127.0.0.1 e perfil temporário.
const proc = spawn(CHROME, [
  `--remote-debugging-port=${PORTA}`, '--remote-debugging-address=127.0.0.1',
  `--user-data-dir=${PERFIL}`, '--disable-gpu', '--hide-scrollbars', 'about:blank',
], { stdio: 'ignore' });
const encerrar = () => { try { proc.kill(); } catch {} };
process.on('exit', encerrar);

let alvo;
for (let i = 0; i < 50 && !alvo; i++) {
  try {
    const lista = await (await fetch(`http://127.0.0.1:${PORTA}/json/list`)).json();
    alvo = lista.find((t) => t.type === 'page');
  } catch { /* ainda subindo */ }
  if (!alvo) await dormir(200);
}
if (!alvo) { encerrar(); throw new Error('Não consegui conectar ao Chromium.'); }

const ws = new WebSocket(alvo.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));
let seq = 0; const pend = new Map(); const ouvintes = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else ouvintes.forEach((f) => f(m));
});
const enviar = (method, params = {}) => new Promise((res, rej) => {
  const id = ++seq;
  pend.set(id, (m) => (m.error ? rej(new Error(method + ': ' + JSON.stringify(m.error))) : res(m.result)));
  ws.send(JSON.stringify({ id, method, params }));
});
await enviar('Page.enable');
await enviar('Network.enable');

async function ir(url, extra = 800) {
  const carregou = new Promise((r) => {
    const f = (m) => { if (m.method === 'Page.loadEventFired') { ouvintes.splice(ouvintes.indexOf(f), 1); r(); } };
    ouvintes.push(f);
  });
  await enviar('Page.navigate', { url });
  await carregou;
  await dormir(extra);
}
async function avaliar(expr) {
  const r = await enviar('Runtime.evaluate', { expression: expr, returnByValue: true });
  return r.result.value;
}
async function capturar(nome, url, larguras, extra = 800) {
  const medidas = [];
  for (const w of larguras) {
    await enviar('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: false });
    await ir(BASE + url, extra);
    const alt = await avaliar('document.documentElement.scrollHeight');
    await enviar('Emulation.setDeviceMetricsOverride', { width: w, height: Math.min(alt, 6000), deviceScaleFactor: 1, mobile: false });
    await dormir(200);
    const m = await avaliar(`(() => { const d = document.documentElement; return { sw: d.scrollWidth, vw: window.innerWidth, h1: document.querySelectorAll('h1').length,
       pequenos: [...document.querySelectorAll('a.btn, button, summary, input:not([type=checkbox]), select, .app__lateral a, .menu-movel a')]
         .filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.height < 43.5 || r.width < 43.5); })
         .map((e) => (e.textContent.trim().slice(0, 20) || e.tagName) + ' ' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height)) }; })()`);
    const shot = await enviar('Page.captureScreenshot', { format: 'png' });
    writeFileSync(`${SAIDA}/${nome}-${w}.png`, Buffer.from(shot.data, 'base64'));
    medidas.push({ nome, w, rolagemH: m.sw > m.vw + 1, h1: m.h1, alvosPequenos: m.pequenos });
  }
  return medidas;
}

const todas = [];
try {
  // Login (sem sessão)
  todas.push(...await capturar('admin-login', '/admin/login.php', [360, 1280], 300));
  // Entra e injeta o cookie no navegador
  const sessao = await entrar();
  await enviar('Network.setCookie', { name: 'tutor_sessao', value: sessao, domain: 'localhost', path: '/', httpOnly: true, sameSite: 'Lax' });
  const L = [320, 360, 768, 1280];
  todas.push(...await capturar('admin-lista', '/admin/aulas.php', L, 500));
  todas.push(...await capturar('admin-nova', '/admin/aula-form.php', L, 500));
  todas.push(...await capturar('admin-editar', '/admin/aula-form.php?id=2', L, 3500));
  todas.push(...await capturar('admin-excluir', '/admin/aula-excluir.php?id=3', [360, 1280], 500));
} finally {
  encerrar();
}

let problemas = 0;
for (const m of todas) {
  const ruim = m.rolagemH || m.h1 !== 1 || m.alvosPequenos.length > 0;
  if (ruim) problemas++;
  console.log(`${m.nome.padEnd(14)} ${String(m.w).padStart(4)}px  rolagemH=${m.rolagemH ? 'SIM' : 'não'}  h1=${m.h1}  alvos<44=${m.alvosPequenos.length}${m.alvosPequenos.length ? ' ' + JSON.stringify(m.alvosPequenos) : ''}`);
}
console.log(problemas === 0 ? 'MEDIÇÃO: tudo ok' : `MEDIÇÃO: ${problemas} tela(s) com problema`);
process.exit(0);
