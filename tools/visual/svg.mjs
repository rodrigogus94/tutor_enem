// Renderiza um SVG em PNG (claro e escuro) para conferir o desenho. Uso: node svg.mjs <arquivo.svg> <prefixo-de-saida>
import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
const [file, out] = [process.argv[2], process.argv[3]];
const browser = await chromium.launch();
for (const scheme of ['light', 'dark']) {
  const page = await browser.newPage({ viewport: { width: 1000, height: 570 }, colorScheme: scheme });
  await page.goto(pathToFileURL(file).href);
  await page.screenshot({ path: `${out}-${scheme}.png` });
  await page.close();
}
await browser.close();
