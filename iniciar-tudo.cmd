@echo off
rem Levanta o Tutor Enem inteiro: os conteineres (Tailscale + site + IA) e o sistema local (IA, site de aulas e app de questoes).
rem Uso: iniciar-tudo.cmd                  (tudo)
rem      iniciar-tudo.cmd docker           (so os conteineres, o link https://tutor-enem.<rede>.ts.net)
rem      iniciar-tudo.cmd local            (so neste computador, em portas livres)
rem      iniciar-tudo.cmd docker -Reconstruir   (refaz as imagens depois de mudar o codigo)
rem      acrescente -Abrir para abrir o navegador
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tutor.ps1" iniciar %*
echo.
pause
