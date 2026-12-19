// Tira prints da interface em celular e desktop e confere erros de console e rolagem horizontal.
// Uso: node shots.mjs <url-base> <rotulo> [claro|escuro] [celular,desktop] [altura-máxima-em-px]   (ex.: node shots.mjs http://127.0.0.1:8767 antes escuro celular)
// As capturas ficam em tools/visual/shots/<rotulo>/ (fora do Git: podem conter imagens de provas).
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const base = process.argv[2] || 'http://127.0.0.1:8767';
const label = process.argv[3] || 'atual';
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
  page.on('requestfailed', r => problems.push(`[${vp.name}] requisição falhou: ${r.url()}`));
  page.on('dialog', d => d.accept());
  const shot = async (name) => {
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.screenshot({ path: `${out}${vp.name}-${name}.png`, fullPage: true,
      ...(maxH && h > maxH ? { clip: { x: 0, y: 0, width: vp.width, height: maxH } } : {}) });
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (over > 0) problems.push(`[${vp.name}] ${name}: rolagem horizontal de ${over}px`);
  };
  const tab = async (name) => {                         // menu lateral no desktop, menu "Menu" no celular
    if (vp.width >= 1024) await page.click(`.app__lateral a[data-tab="${name}"]`);
    else { await page.click('.menu-movel summary'); await page.click(`#menu-movel a[data-tab="${name}"]`); }
    await page.waitForTimeout(500);
  };

  await page.goto(base);
  await page.waitForSelector('#passo .card');
  await shot('01-estudar');
  // explicação (se for a primeira) -> questão
  if (await page.locator('text=Entendi, ir para as questões').count()) {
    await page.click('text=Entendi, ir para as questões'); await page.waitForSelector('#alts');
    await shot('02-estudar-questao');
  }
  if (await page.locator('#alts').count()) {
    await page.keyboard.press('A'); await page.waitForSelector('#go'); await page.waitForTimeout(300);
    await shot('03-estudar-feedback');
  }
  await tab('plano'); await shot('04-plano');
  await tab('dominio'); await shot('05-dominio');
  await tab('provao'); await shot('06-provao-inicio');
  await page.click('text=/Mini-diagnóstico/'); await page.waitForSelector('#timer'); console.log(vp.name, 'cronômetro:', await page.textContent('#timer')); await shot('07-provao-prova');
  await page.click('#provao .alts button >> nth=1'); await page.waitForTimeout(300);
  await page.click('text=Encerrar e ver relatório'); await page.waitForSelector('text=Relatório do provão'); await shot('08-provao-relatorio');
  await tab('redacao');
  await page.waitForSelector('#r-texto');
  await page.fill('#r-texto', 'A desigualdade no acesso a documentos básicos revela falhas históricas na atuação estatal brasileira. Portanto, medidas coordenadas entre governo e sociedade civil precisam ser implementadas com urgência.\n'.repeat(5));
  await page.click('text=Analisar linhas e cópia'); await page.waitForTimeout(500);
  await shot('09-redacao');
  await tab('buscar'); await page.fill('#q', 'porcentagem'); await page.click('text=Buscar >> nth=-1'); await page.waitForTimeout(600);
  await shot('10-buscar');
  await page.close();
}
await browser.close();
console.log(problems.length ? 'PROBLEMAS:\n' + problems.join('\n') : 'sem erros de console nem rolagem horizontal');
