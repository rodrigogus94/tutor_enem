# Demo hospedada: o que falta decidir e como publicar

**Estado:** não publicada. O que está pronto: imagem Docker (não construída aqui, P16), `DEMO_MODE=1` (perfil de exemplo em memória, nada gravado, IA desligada, sem chaves) e o roteiro de demonstração.

## Decisões que só o Rodrigo pode tomar
> Levantamento completo em [pesquisa-licenca.md](pesquisa-licenca.md); rascunho de pedido ao Inep em [pedido-autorizacao-inep.md](pedido-autorizacao-inep.md).

1. **Licença das provas (P2, P3).** Confirmado: o portal do Inep declara CC BY-ND 3.0; os PDFs das provas não trazem aviso de licença. A demo é um site público que mostra imagens de questões do Inep. Os PDFs de prova não têm licença confirmada (as páginas do portal citam CC BY-ND 3.0, "sem derivações", e recortar a questão em imagem pode contar como adaptação). Opções:
   - **A.** a pesquisa de licença concluir que pode exibir: publicar com as imagens;
   - **B.** não pode: a demo mostraria só a interface com o texto das habilidades da Matriz (que tem licença clara), busca nas habilidades, agenda e relatórios, **sem imagens de questões**. Isso exige uma pequena mudança (modo demo sem imagens), que eu faço depois da decisão;
   - **C.** pedir autorização ao Inep.
2. **Onde hospedar (P5).** Busca de 17/12/2026 em blogs, a conferir nas páginas oficiais: Render (plano gratuito com Docker, 512 MB, dorme após 15 min parado); Hugging Face Spaces (Docker parece exigir plano pago); Railway e Fly.io (créditos pequenos ou só teste); Oracle Cloud (VM Always Free, roda sempre, exige cartão). Não escolhi nem testei nenhum.
3. **Licença do código (P4)**, que vale para o repositório público.

## Opção B já está construída (D27)
```bash
python scripts/build_demo_db.py                       # data/db/demo.db, sem texto nem imagem de questões
DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=data/db/demo.db python scripts/serve.py
# ou: DEMO_MODE=1 DEMO_NO_IMAGES=1 TUTOR_DB=/app/data/db/demo.db docker compose up --build
```
Para publicar, copie **só `data/db/demo.db`** para o volume da hospedagem (não copie `data/images`, `data/raw` nem `tutor.db`).

## Checklist de publicação (depois das decisões)
- [ ] `DEMO_MODE=1` na hospedagem; nenhuma variável de chave de API configurada.
- [ ] `TUTOR_ALLOWED_HOSTS=<endereço público da demo>` (sem isso, a API recusa o acesso com erro 400; D28).
- [ ] Lembrar que a demonstração tem **um estado único em memória para todos os visitantes** (serve para mostrar, não para vários usuários ao mesmo tempo).
- [ ] Banco e imagens montados no volume `./data` (não vão no repositório nem na imagem); conferir que só o que a licença permite está lá.
- [ ] Abrir a URL num celular e num desktop (P15); testar o botão "Reiniciar demonstração".
- [ ] Confirmar que a aba Redação diz que a IA está desligada.
- [ ] Rodar `docker compose up --build` localmente antes (P16).
- [ ] Colocar o link no README e no relatório final.
