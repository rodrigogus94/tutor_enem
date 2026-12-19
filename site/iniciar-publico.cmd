@echo off
rem Sobe o site para um TESTE PUBLICO pela internet, usando o Tailscale Funnel (o seu computador vira o servidor).
rem
rem   NAO VERIFICADO com o Tailscale de verdade: a logica foi testada com um Tailscale de mentira (ver tests/test_publico_cmd.py).
rem   Veja site\GOOGLE.md (secao "Tailscale") antes do primeiro uso.
rem
rem Uso: iniciar-publico.cmd                 (porta local 8091, porta publica 443)
rem      iniciar-publico.cmd 9000            (outra porta local)
rem      iniciar-publico.cmd 8091 8443       (porta publica 8443: o endereco fica https://SEU-PC.SEU-TAILNET.ts.net:8443/)
rem A porta publica do Funnel so pode ser 443, 8443 ou 10000. Use outra se a 443 ja serve outro projeto (veja: tailscale funnel status).
rem Para parar: Ctrl+C nesta janela (ou parar-publico.cmd).
setlocal EnableExtensions
cd /d "%~dp0"
set "PORTA=%~1"
if "%PORTA%"=="" set "PORTA=8091"
set "PUBLICA=%~2"
if "%PUBLICA%"=="" set "PUBLICA=443"
if not "%PUBLICA%"=="443" if not "%PUBLICA%"=="8443" if not "%PUBLICA%"=="10000" (
  echo A porta publica do Funnel so pode ser 443, 8443 ou 10000. Voce pediu "%PUBLICA%".
  exit /b 1
)

where php >nul 2>nul
if errorlevel 1 (
  echo PHP nao encontrado no PATH. Instale o PHP ou abra um terminal onde o comando "php" funcione.
  exit /b 1
)
where tailscale >nul 2>nul
if errorlevel 1 (
  echo Tailscale nao encontrado. Instale em https://tailscale.com/download, entre na sua conta e rode de novo.
  exit /b 1
)

rem Nome publico desta maquina no Tailscale (ex.: meu-pc.meu-tailnet.ts.net)
set "HOST="
for /f "usebackq delims=" %%h in (`powershell -NoProfile -Command "try { (tailscale status --json | ConvertFrom-Json).Self.DNSName.TrimEnd('.') } catch { '' }"`) do set "HOST=%%h"
if "%HOST%"=="" (
  echo Nao consegui descobrir o nome desta maquina no Tailscale. Voce esta conectado? Rode: tailscale status
  exit /b 1
)
echo %HOST% | findstr /i /c:".ts.net" >nul
if errorlevel 1 (
  echo O nome "%HOST%" nao termina em .ts.net. Ligue o MagicDNS e o HTTPS no painel do Tailscale e tente de novo.
  exit /b 1
)

rem Primeira porta local livre a partir da escolhida
set "LIVRE=%PORTA%"
for /f "delims=" %%p in ('powershell -NoProfile -Command "$u=(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue).LocalPort; $p=[int]%PORTA%; while($u -contains $p){$p++}; $p"') do set "LIVRE=%%p"
if not "%LIVRE%"=="%PORTA%" echo A porta %PORTA% esta ocupada. Usando a porta %LIVRE%.
set "PORTA=%LIVRE%"

rem Endereco publico completo (com a porta, se nao for a 443)
set "BASEURL=https://%HOST%"
if not "%PUBLICA%"=="443" set "BASEURL=https://%HOST%:%PUBLICA%"

rem Banco SEPARADO do seu banco pessoal: so existe contas de teste e o progresso delas
set "BANCO=%~dp0database\teste-publico.sqlite"
set "PHPOPC=-d extension=pdo_sqlite -d extension=sqlite3"
php -m | findstr /b /i /c:"curl" >nul
if errorlevel 1 set "PHPOPC=%PHPOPC% -d extension=curl"
if not exist "%BANCO%" (
  echo Criando o banco de teste publico, separado do seu banco pessoal...
  php %PHPOPC% database\instalar.php --db="%BANCO%"
  if errorlevel 1 exit /b 1
  echo.
  echo ATENCAO - ANOTE a senha do administrador acima: ela NAO sera mostrada de novo. Depois troque com database\trocar-senha.php
  echo.
)

rem Atualiza o banco existente para a versao atual do site (idempotente: se ja esta atualizado, nao faz nada)
php %PHPOPC% database\migrar.php --db="%BANCO%"
if errorlevel 1 (
  echo Nao consegui atualizar o banco de teste publico. Faca uma copia de %BANCO% e me envie a mensagem acima.
  exit /b 1
)

rem Acrescenta assuntos, videos e textos de apoio novos (nao apaga contas, progresso nem o que voce editou no painel)
php %PHPOPC% database\atualizar-conteudo.php --db="%BANCO%"
if errorlevel 1 (
  echo Nao consegui atualizar o conteudo do banco de teste publico. Faca uma copia de %BANCO% e me envie a mensagem acima.
  exit /b 1
)

rem Modo publico: nada do app local, progresso so de quem entra pelo Google, cookie Secure, retorno do Google no endereco publico
set "TUTOR_DB_DSN=sqlite:%BANCO:\=/%"
set "TUTOR_ALUNO_UNICO=0"
set "TUTOR_FORCAR_HTTPS=1"
set "TUTOR_SITE_URL=%BASEURL%"
set "TUTOR_GOOGLE_REDIRECT_URI=%BASEURL%/google-callback.php"

rem Chat de duvidas com IA: liga quando o servico de IA ja foi iniciado uma vez (iniciar-ia.cmd cria o segredo compartilhado)
if exist "app\ia-token.local" (
  set /p TUTOR_IA_TOKEN=<"app\ia-token.local"
  set "TUTOR_IA_URL=http://127.0.0.1:8788"
  echo Chat de duvidas com IA ligado. Deixe o iniciar-ia.cmd aberto em outra janela.
)

if not exist "app\config.local.php" if "%TUTOR_GOOGLE_CLIENT_ID%"=="" (
  echo AVISO: sem app\config.local.php o botao "Entrar com Google" nao aparece. Copie app\config.local.php.exemplo e preencha.
)
if exist "app\config.local.php" (
  findstr /c:"contato_email" "app\config.local.php" >nul
  if errorlevel 1 echo AVISO: defina 'contato_email' em app\config.local.php: ele aparece na pagina de privacidade.
)

echo.
echo Iniciando o site na porta local %PORTA% ...
start "Tutor Enem - site publico" /min cmd /c php %PHPOPC% -S 127.0.0.1:%PORTA% -t "%~dp0public" "%~dp0roteador.php"
ping -n 3 127.0.0.1 >nul
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:%PORTA%/index.php' -TimeoutSec 8; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if errorlevel 1 (
  echo O site nao respondeu na porta %PORTA%. Veja a janela minimizada "Tutor Enem - site publico".
  call :parar
  exit /b 1
)

echo.
echo ================================================================
echo  Site publico:  %BASEURL%/
echo.
echo  No Google Cloud, o URI de redirecionamento autorizado deve ser:
echo    %BASEURL%/google-callback.php
echo.
echo  Mantenha esta janela aberta. Para encerrar: Ctrl+C.
echo  Lembre: o seu computador precisa ficar ligado e acordado.
echo ================================================================
echo.
if "%PUBLICA%"=="443" (
  call tailscale funnel %PORTA%
) else (
  call tailscale funnel --https=%PUBLICA% %PORTA%
)

call :parar
echo Encerrado. Confira que nada ficou publico com:  tailscale funnel status
exit /b 0

:parar
rem Encerra SO o servidor PHP desta porta (pelo numero do processo), nunca por nome.
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %PORTA% -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"
exit /b 0
