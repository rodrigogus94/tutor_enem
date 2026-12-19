@echo off
rem Encerra o servidor do teste publico (porta local 8091, ou a que voce passar). So mexe no processo que escuta essa porta.
rem O Funnel do Tailscale termina sozinho quando a janela do iniciar-publico.cmd e fechada; confira com:  tailscale funnel status
set "PORTA=%~1"
if "%PORTA%"=="" set "PORTA=8091"
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort %PORTA% -State Listen -ErrorAction SilentlyContinue; if ($c) { $c | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force; Write-Host ('Servidor encerrado (PID ' + $_.OwningProcess + ')') } } else { Write-Host 'Nada escutando na porta %PORTA%.' }"
