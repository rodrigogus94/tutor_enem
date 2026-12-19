@echo off
rem Sobe o site de aulas do Tutor Enem na pasta certa, nao importa de onde voce execute.
rem Procura sozinho uma porta livre (a 8000 costuma estar ocupada pelo Docker) e usa 127.0.0.1.
rem Uso: iniciar.cmd            (tenta a porta 8080 e sobe a partir dela)
rem      iniciar.cmd 9000       (comeca a procurar na 9000)
setlocal
cd /d "%~dp0"
set "PORTA=%~1"
if "%PORTA%"=="" set "PORTA=8080"
set "PHPOPC=-d extension=pdo_sqlite -d extension=sqlite3"

where php >nul 2>nul
if errorlevel 1 (
  echo PHP nao foi encontrado no PATH. Instale o PHP ou abra um terminal onde o comando "php" funcione.
  exit /b 1
)

rem Primeira porta livre a partir da escolhida (olha IPv4 e IPv6).
set "LIVRE=%PORTA%"
for /f "delims=" %%p in ('powershell -NoProfile -Command "$u=(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue).LocalPort; $p=[int]%PORTA%; while($u -contains $p){$p++}; $p"') do set "LIVRE=%%p"
if not "%LIVRE%"=="%PORTA%" echo A porta %PORTA% esta ocupada (talvez pelo Docker). Usando a porta %LIVRE%.
set "PORTA=%LIVRE%"

if not exist "database\tutor.sqlite" (
  echo Banco ainda nao existe. Criando agora; anote a senha do administrador que vai aparecer:
  echo.
  php %PHPOPC% database\instalar.php
  if errorlevel 1 exit /b 1
  echo.
)

echo.
echo ================================================================
echo  Site:   http://127.0.0.1:%PORTA%/
echo  Admin:  http://127.0.0.1:%PORTA%/admin/login.php
echo  Para parar: Ctrl+C nesta janela (ou execute parar.cmd)
echo ================================================================
echo.
php %PHPOPC% -S 127.0.0.1:%PORTA% -t "%~dp0public" "%~dp0roteador.php"
