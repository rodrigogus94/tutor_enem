@echo off
rem Mostra o que esta no ar (conteineres, Tailscale e processos locais) e se cada endereco responde.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tutor.ps1" situacao
echo.
pause
