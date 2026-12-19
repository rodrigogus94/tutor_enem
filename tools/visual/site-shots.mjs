// Tira prints do site de aulas (PHP) em celular e desktop e confere erros de console, requisições que falham e rolagem horizontal.
// Uso: node site-shots.mjs <url-base> <rotulo> [claro|escuro] [celular,desktop] [altura-máxima-em-px]
//      (ex.: node site-shots.mjs http://127.0.0.1:8765 site claro celular,desktop 1400)
// Só páginas públicas e do aluno: o admin tem teste próprio (site/testes/teste-crud.sh).
// As capturas ficam em tools/visual/shots/<rotulo>/ (fora do Git).
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const base = (process.argv[2] || 'http://127.0.0.1:8765').replace(/\/$/, '');
const label = process.argv[3] || 'site';
const out = new URL(`./shots/${label}/`, import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
mkdirSync(out, { recursive: true });

const scheme = process.argv[4] === 'escuro' ? 'dark' : 'light';
const wanted = (process.argv[5] || 'celular,desktop').split(',');
const maxH = Number(process.argv[6]) || 0;
const viewports = [{ name: 'celular', width: 390, height: 844 }, { name: 'desktop', width: 1280, height: 800 }].filter(v => wanted.includes(v.name));
const problems = [];
const browser = await chromium.launch();

for (const vp of viewports) {
  const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height }, colorScheme: scheme });
  page.on('console', m => m.type() === 'error' && problems.push(`[${vp.name}] console: ${m.text()}`));
  page.on('pageerror', e => problems.push(`[${vp.name}] erro de página: ${e.message}`));
  // O player do YouTube pode ser bloqueado em ambiente sem internet; só registra falhas do próprio site.
  page.on('requestfailed', r => r.url().startsWith(base) && problems.push(`[${vp.name}] requisição falhou: ${r.url()}`));
  page.on('response', r => r.url().startsWith(base) && r.status() >= 400 && problems.push(`[${vp.name}] HTTP ${r.status()}: ${r.url()}`));

  const shot = async (name) => {
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.screenshot({ path: `${out}${vp.name}-${name}.png`, fullPage: true,
      ...(maxH && h > maxH ? { clip: { x: 0, y: 0, width: vp.width, height: maxH } } : {}) });
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (over > 0) problems.push(`[${vp.name}] ${name}: rolagem horizontal de ${over}px`);
  };
  const abrir = async (caminho, nome) => { await page.goto(base + caminho); await page.waitForLoadState('load'); await shot(nome); };

  await abrir('/index.php', '01-inicio');
  await abrir('/painel.php', '02-painel');
  await abrir('/biblioteca.php', '03-biblioteca');
  await abrir('/biblioteca.php?area=matematica', '04-biblioteca-matematica');
  await abrir('/aula.php?id=1', '05-aula');

  // Marcar como concluída e conferir o chip.
  await page.click('text=Marcar como concluída');
  await page.waitForLoadState('load');
  if (!(await page.locator('.subtitulo .chip--ok').count())) problems.push(`[${vp.name}] a aula não ficou como concluída`);
  await shot('06-aula-concluida');
  await page.click('text=Desmarcar conclusão');   // deixa o banco como estava
  await page.waitForLoadState('load');
}

await browser.close();
if (problems.length) { console.log('PROBLEMAS:\n' + problems.join('\n')); process.exitCode = 1; }
else console.log('sem problemas de console, rede ou rolagem horizontal. Capturas em', out);
