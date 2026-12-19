# Prints da interface (ferramenta de desenvolvimento)

Tira capturas de todas as telas do app em celular (390 px) e desktop (1280 px) e avisa de erros de console e de rolagem horizontal. **Não faz parte do app nem da imagem Docker.**

```bash
cd tools/visual
npm install                       # instala o Playwright (versão fixa em package.json) e depois: npx playwright install chromium
# em outro terminal, na raiz: DEMO_MODE=1 python scripts/serve.py --port 8767
node shots.mjs http://127.0.0.1:8767 meu-rotulo    # capturas em tools/visual/shots/meu-rotulo/
```
As capturas ficam fora do Git (`tools/visual/shots/`), porque mostram imagens de provas.

## Capturas do README
```bash
python scripts/build_demo_db.py
DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py --port 8768
node shots.mjs http://127.0.0.1:8768 docs claro celular,desktop 1150     # 1150 = altura máxima em px
```
Use sempre o modo sem imagens para as capturas que vão ao repositório (`docs/img/`).

## Site de aulas (PHP)
```bash
python scripts/export_site_seed.py
php -d extension=pdo_sqlite -d extension=sqlite3 site/database/instalar.php --db=C:/pasta/temporaria/teste.sqlite   # anote a senha, se for usar o admin
TUTOR_DB_DSN=sqlite:C:/pasta/temporaria/teste.sqlite php -d extension=pdo_sqlite -d extension=sqlite3 -S 127.0.0.1:8765 -t site/public
node site-shots.mjs http://127.0.0.1:8765 site claro celular,desktop     # capturas em tools/visual/shots/site/
```
Use sempre um banco de teste: o script marca e desmarca uma aula como concluída. Só cobre as páginas públicas e do aluno; o admin é coberto por `site/testes/teste-crud.sh`.
