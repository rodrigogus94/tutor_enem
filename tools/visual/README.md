# Prints da interface (ferramenta de desenvolvimento)

Tira capturas de todas as telas do app em celular (390 px) e desktop (1280 px) e avisa de erros de console e de rolagem horizontal. **Não faz parte do app nem da imagem Docker.**

```bash
cd tools/visual
npm install                       # instala o Playwright (versão fixa em package.json) e depois: npx playwright install chromium
# em outro terminal, na raiz: DEMO_MODE=1 python scripts/serve.py --port 8767
node shots.mjs http://127.0.0.1:8767 meu-rotulo    # capturas em tools/visual/shots/meu-rotulo/
```
As capturas ficam fora do Git (`tools/visual/shots/`), porque mostram imagens de provas.
