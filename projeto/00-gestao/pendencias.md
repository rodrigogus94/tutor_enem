# Pendências do projeto

Lista viva. Atualizada em 17/12/2026. Cada item diz quem faz, por que importa e o que acontece se ficar sem fazer.

## Para o Rodrigo fazer

| # | Pendência | Por que importa | Se não for feito |
|---|---|---|---|
| P1 | Preencher à mão `config/prerequisitos_mt.yaml` (30 habilidades; escrever o nome em `revisado_por`) e rodar `python scripts/load_prereqs.py` | Regra do projeto: o grafo é definido e revisado por você, nunca gerado por IA. É o que impede a dificuldade de subir sem a base | O motor roda com todas as habilidades liberadas; o ablation de "pré-requisitos" e a agenda por lacuna ficam sem sentido |
| P2 | Conferir o rodapé de licença em uma página do Inep (frase CC BY-ND 3.0) e a ficha técnica dos PDFs de prova | A frase veio de leitura automatizada, não conferida por pessoa | A decisão D4 (repositório só com metadados) segue como está |
| P3 | Dizer quando fazer a **pesquisa de licença** (você já autorizou a busca na internet) | Define se a demo pública pode mostrar imagens de questões e o que vai para o GitHub | Demo e repositório ficam restritos ao mínimo seguro |
| P4 | Escolher a **licença do código** (MIT, Apache-2.0, GPL etc.) | Necessária no README e no repositório público | Repositório sai sem licença |
| P5 | Escolher onde **hospedar a demo** (vou listar planos gratuitos atuais antes, na Fatia 5) | Demo hospedada é uma das quatro entregas | Fica só repositório e vídeo |
| P6 | Dizer quais **provedores de API** suportar primeiro (DeepSeek, OpenAI, Anthropic, Ollama) | Fatia 5: interface de provedores e geração na montagem | Implemento só a interface e um provedor local de teste |
| P7 | Informar a **VRAM** da placa (6 ou 8 GB) | O app só oferece modelo local se couber | Modelo local fica desligado por padrão |
| P8 | **Revisar por amostragem** as explicações geradas e escrever os comentários autorais das questões mais erradas (níveis 3 e 4 do feedback) | Só o seu "revisada = verdadeiro" libera o texto gerado como confiável | Explicações geradas continuam rotuladas "não revisada" |
| P9 | Informar a **hora de entrega** na segunda (21/12) | Define se a manhã de segunda conta como tempo de trabalho | Planejo só até domingo à noite |
| P11 | Decidir se adota o limiar de domínio **0,80** (hoje 0,85, como no prompt). Detalhes em `projeto/07-qualidade/avaliacao-motor.md`, seção 7 | Recomendado pelo simulador: revocação sobe de ~0,33 para ~0,62 com precisão ~0,90 | Mantém 0,85: motor muito conservador, declara só um terço dos que dominaram |
| P12 | **Seus próprios testes manuais** do que já foi entregue (rodar `pytest`, montar o banco com os scripts, abrir as imagens das questões, conferir se o motor se comporta como você espera) e me avisar do que achar estranho | Os testes automáticos só cobrem o que eu previ; a sua conferência pega o resto (a questão 180 foi um exemplo: só apareceu olhando a imagem) | Erros que passaram despercebidos seguem no projeto até a demo |
| P10 | Commit e push de cada fatia (mensagens entregues por mim) | Combinado: só você sobe o código | |

## Para o assistente fazer (em aberto)

| # | Pendência | Quando |
|---|---|---|
| A1 | Taxa de acerto por item e distribuição das alternativas (arquivo de resultados de 1,7 GB, leitura em fluxo) | Depois do motor; Elo inicial usa o parâmetro `b` do Inep até lá |
| A2 | Ler o Edital 2023 (durações e regras do dia de prova) | Fatia 5 (provão) |
| A3 | Verificar link e licença das fontes didáticas candidatas (MEC RED, PNLD, TV Escola, Univesp) | Fatia 4 (explicações com fonte e vídeos) |
| A4 | Licença das redações comentadas da cartilha | Fatia 5 (redação com IA) |
| A5 | ~~Importar mais anos~~ **Feito: 2020 a 2025.** Anos anteriores (2017 a 2019) usam outro padrão de nome de arquivo; ver se vale a pena | Concluída em 17/12/2026 |
| A6 | Demais áreas de conhecimento | Só se sobrar tempo |

## Concluídas
- [x] Aprovação da Fase 0 e do plano (17/12/2026)
- [x] Área inicial: Matemática (17/12/2026)
- [x] Prazo: segunda, 21/12/2026
