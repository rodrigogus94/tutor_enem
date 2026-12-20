@echo off
rem Faz os conteineres subirem sozinhos quando voce entra no Windows (tarefa agendada "TutorEnemDocker").
rem Para desfazer: iniciar-automatico.cmd -Remover
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tutor.ps1" automatico %*
echo.
pause
