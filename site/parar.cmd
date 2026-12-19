@echo off
rem Encerra os servidores PHP deste projeto (so os que servem a pasta site\public deste projeto).
powershell -NoProfile -Command "$n=0; Get-CimInstance Win32_Process -Filter \"Name='php.exe'\" | Where-Object { $_.CommandLine -like '*tutor_enem*site*public*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $n++; Write-Host ('Servidor encerrado (PID ' + $_.ProcessId + ')') }; if ($n -eq 0) { Write-Host 'Nenhum servidor do Tutor Enem estava rodando.' }"
