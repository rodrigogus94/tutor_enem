# Ficha do projeto: Tutor adaptativo para o Enem (MVP)

**Código:** 2026-001 · **Versão:** 1.0 · **Data:** 17/12/2026 · **Status:** Aprovado
**Dono do projeto:** Rodrigo · **Aprovador:** Rodrigo · **Tipo:** software · **Modo:** completo

## 1. Objetivo (1 frase)
Entregar até 21/12/2026 um MVP de tutor individual para o Enem que acompanha o aluno por habilidade, ajusta a dificuldade de forma gradual, funciona offline com conteúdo de fonte oficial citada e pode ser demonstrado (demo hospedada, repositório público e vídeo), com resultados medidos em números.

## 2. Contexto e motivo
Projeto de apresentação para uma proposta de emprego. Os avaliadores precisam ver o projeto funcionando sem instalar nada, e quem instalar precisa confiar no que está rodando. O valor para quem avalia está em três pontos: rigor (fonte para tudo, medição, ablation), engenharia (testes, offline comprovado) e documentação.

## 3. Partes interessadas
| Nome / Grupo | Papel | Interesse / Expectativa | Influência (A/M/B) |
|---|---|---|---|
| Rodrigo | Dono e aprovador | Entregar na segunda um projeto demonstrável e bem documentado | A |
| Avaliadores da vaga | Patrocinador (decide) | Ver funcionando sem instalar; qualidade técnica e números | A |
| Estudante do Enem | Usuário final (hipotético no MVP) | Estudar com trilha, agenda e feedback | M |

## 4. Restrições
- Prazo: **segunda, 21/12/2026** (quatro dias, de 17 a 20/12, mais a manhã de segunda para ajustes finais).
- Orçamento / recursos: uma pessoa mais o assistente; máquina de desenvolvimento com RTX 3050, Ryzen 5 8600G e 32 GB de RAM (não assumir para os usuários); hospedagem gratuita; teto de gasto em qualquer API.
- Tecnologia: Python, FastAPI, SQLite, pytest, interface web local. Provedores de geração intercambiáveis, sempre opcionais.
- Regras: licença dos dados do Inep a verificar antes de empacotar questões; chaves de API nunca no repositório nem no banco; consentimento antes de enviar texto do aluno a uma API; nenhum dado pessoal gravado na demo.

## 5. Princípios do projeto (valem para todas as decisões)
1. **Sem fonte, não entra.** Todo conteúdo exibido tem origem registrada e validada. Nada de URL, texto, licença ou resultado inventado.
2. **Offline e determinístico primeiro.** O produto completo roda sem internet, sem GPU e sem IA generativa. O motor decide; o LLM só acrescenta, atrás de flag.
3. **Menor fatia que prova o valor.** Com quatro dias, cortar escopo é obrigatório e fica registrado como "fora do escopo", não escondido.
4. **Nada é "pronto" sem evidência.** Teste rodado, número medido, demonstração feita.
5. **Seguro por padrão.** Sem telemetria, sem chave no servidor, sem dado pessoal na demo.

## 6. Entregas esperadas (alto nível)
- Repositório público com README, instalação em um comando, Dockerfile e testes (incluindo teste de offline sem chamadas de rede).
- Demo hospedada em DEMO_MODE.
- Vídeo de 3 a 5 minutos com corte de internet no meio da sessão.
- Relatório com números (medições do motor, ablation, validador) e FONTES.md / DECISOES.md.
- A fatia exata de funcionalidades será definida na Fase 2 (escopo).

## 7. Premissas e pendências
- [PREMISSA] Prazo final é segunda, 21/12/2026 (confirmado em 17/12/2026). Hora de entrega não informada.
- [PREMISSA] A pasta tutor_enem é a raiz do repositório; documentação do método em `projeto/`.
- [PENDENTE] Licença dos dados do Inep (Termo de Uso do gov.br e Leia-me dos microdados): define se questões entram no repositório ou só metadados mais script de download.
- [PENDENTE] Área inicial do MVP.
- [PENDENTE] Provedores de API a suportar primeiro; onde hospedar a demo; licença do código; VRAM da placa (6 ou 8 GB).

## 8. Aprovação
| Fase | Aprovado por | Data |
|---|---|---|
| 0. Iniciação | Rodrigo | 17/12/2026 |
