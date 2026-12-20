@echo off
rem Para o que o iniciar-tudo subiu. Uso: parar-tudo.cmd [docker|local]
rem Os dados ficam guardados (volumes do Docker e bancos locais): iniciar-tudo.cmd sobe de novo do mesmo ponto.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tutor.ps1" parar %*
echo.
pause
