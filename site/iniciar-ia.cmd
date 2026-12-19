@echo off
rem Sobe o servico de IA do chat de duvidas (orquestrador, RAG por assunto e DeepSeek). Deixe esta janela aberta.
rem Antes: defina a chave do DeepSeek so no seu ambiente (Windows: setx DEEPSEEK_API_KEY "..." e abra um terminal novo).
setlocal
cd /d "%~dp0.."
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "ARQ=site\app\ia-token.local"
if not exist "%ARQ%" (
  "%PY%" -c "import secrets;print(secrets.token_hex(24))" > "%ARQ%"
  echo Segredo entre o site e o servico de IA criado em %ARQ%
)
set /p TUTOR_AI_TOKEN=<"%ARQ%"
if not defined DEEPSEEK_API_KEY echo AVISO: a variavel DEEPSEEK_API_KEY nao esta definida. O chat vai responder so com trechos das fontes.
echo Servico de IA em http://127.0.0.1:8788 - feche esta janela para parar.
"%PY%" scripts\serve_ai.py --port 8788
