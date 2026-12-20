# tutor.ps1 - levanta, para e confere todo o Tutor Enem com um comando (D42). Windows PowerShell 5.1 ou mais novo.
#
#   .\tutor.ps1 iniciar [tudo|docker|local] [-Reconstruir] [-Abrir]
#   .\tutor.ps1 parar    [tudo|docker|local]
#   .\tutor.ps1 situacao
#   .\tutor.ps1 logs [site|ia|ts]
#   .\tutor.ps1 automatico [-Remover]     liga (ou desliga) o inicio dos contineiros quando voce entra no Windows
#
# "docker" = os tres conteineres (Tailscale, site, IA), o link https://tutor-enem.<sua-rede>.ts.net.
# "local"  = o servico de IA, o site de aulas e o app de questoes rodando direto neste computador (portas livres, so em 127.0.0.1).
# Nada aqui mostra chaves ou senhas. So processos iniciados por este script sao parados por ele (guardados em data\run).
# O arquivo e so ASCII de proposito (o PowerShell 5.1 le arquivos sem BOM como ANSI).

param(
    [Parameter(Position = 0)][ValidateSet('iniciar', 'parar', 'situacao', 'logs', 'automatico')][string]$Acao = 'situacao',
    [Parameter(Position = 1)][string]$Alvo = 'tudo',
    [switch]$Reconstruir,
    [switch]$Abrir,
    [switch]$Remover
)

$ErrorActionPreference = 'Continue'      # comandos nativos (docker) escrevem erros no stderr; o codigo de saida e conferido a mao
$Raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
$Compose = Join-Path $Raiz 'deploy\docker-compose.yml'
$EnvArq = Join-Path $Raiz 'deploy\.env'
$Run = Join-Path $Raiz 'data\run'
$Py = Join-Path $Raiz '.venv\Scripts\python.exe'
$Local = @('ia', 'site', 'app')          # ordem de subida; a de parada e a inversa
$Nomes = @{ ia = 'Servico de IA'; site = 'Site de aulas'; app = 'App de questoes' }

function Dizer([string]$t, [string]$cor = 'Gray') { Write-Host $t -ForegroundColor $cor }
function Titulo([string]$t) { Write-Host ''; Write-Host "== $t" -ForegroundColor Cyan }
function Ok([string]$t) { Write-Host "  [ok]  $t" -ForegroundColor Green }
function Aviso([string]$t) { Write-Host "  [!]   $t" -ForegroundColor Yellow }
function Falha([string]$t) { Write-Host "  [x]   $t" -ForegroundColor Red }

# ----------------------------------------------------------------------------- utilidades
function Porta-Livre([int]$de) {
    $usadas = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $_.LocalPort })
    $p = $de
    while ($usadas -contains $p) { $p++ }
    return $p
}

function Ler-Env([string]$arquivo) {
    $m = @{}
    if (Test-Path $arquivo) {
        foreach ($l in Get-Content $arquivo) {
            if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$' -and -not $l.TrimStart().StartsWith('#')) { $m[$Matches[1]] = $Matches[2].Trim('"') }
        }
    }
    return $m
}

function Segredo-Hex([int]$bytes = 24) {
    $b = New-Object byte[] $bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return (($b | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Pid-Arq([string]$nome) { return (Join-Path $Run "$nome.pid") }
function Info-Arq([string]$nome) { return (Join-Path $Run "$nome.json") }

function Vivo([string]$nome) {
    $pa = Pid-Arq $nome
    if (-not (Test-Path $pa)) { return $false }
    $id = [int](Get-Content $pa -ErrorAction SilentlyContinue | Select-Object -First 1)
    return [bool](Get-Process -Id $id -ErrorAction SilentlyContinue)
}

function Http-Ok([string]$url, [int]$seg = 4) {
    try {
        $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec $seg -MaximumRedirection 0 -ErrorAction Stop
        return ($r.StatusCode -ge 200 -and $r.StatusCode -lt 400)
    } catch {
        $resp = $_.Exception.Response
        if ($resp -and [int]$resp.StatusCode -ge 300 -and [int]$resp.StatusCode -lt 400) { return $true }   # redirecionamento = no ar
        if ($resp -and $url -match '/ai/estado$' -and [int]$resp.StatusCode -lt 500) { return $true }        # o servico de IA pede o segredo (401): responder ja basta
        return $false
    }
}

# ----------------------------------------------------------------------------- Docker
function Docker-Pronto {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { return $false }
    & cmd /c 'docker info >nul 2>&1'
    return ($LASTEXITCODE -eq 0)
}

function Docker-Garantir {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Falha 'O comando "docker" nao foi encontrado. Instale o Docker Desktop (https://www.docker.com/products/docker-desktop/) e rode de novo.'
        return $false
    }
    if (Docker-Pronto) { return $true }
    $ao_lado = Join-Path (Split-Path (Split-Path (Split-Path (Get-Command docker).Source))) 'Docker Desktop.exe'
    $exe = @($ao_lado, "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe", "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe", "${env:ProgramFiles(x86)}\Docker\Docker\Docker Desktop.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $exe) { Falha 'O Docker nao esta respondendo e nao achei o Docker Desktop. Abra-o e rode de novo.'; return $false }
    Aviso 'Docker Desktop fechado. Abrindo e esperando (ate 3 minutos)...'
    Start-Process $exe | Out-Null
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 2
        if (Docker-Pronto) { Ok 'Docker Desktop respondendo.'; return $true }
    }
    Falha 'O Docker nao ficou pronto a tempo. Abra o Docker Desktop, espere o icone ficar verde e rode de novo.'
    return $false
}

function Env-Garantir {
    # cria deploy\.env se faltar, com um segredo novo entre o site e a IA; avisa (sem mostrar valores) o que falta
    $novo = -not (Test-Path $EnvArq)
    if ($novo) {
        Copy-Item (Join-Path $Raiz 'deploy\.env.example') $EnvArq
        Aviso 'deploy\.env nao existia: criei a partir do modelo.'
    }
    $e = Ler-Env $EnvArq
    if (-not $e['TUTOR_AI_TOKEN']) {
        $linhas = @(Get-Content $EnvArq) | Where-Object { $_ -notmatch '^\s*TUTOR_AI_TOKEN\s*=' }
        $linhas += "TUTOR_AI_TOKEN=$(Segredo-Hex)"
        Set-Content -Path $EnvArq -Value $linhas -Encoding ASCII
        Ok 'Gerei o segredo entre o site e a IA (TUTOR_AI_TOKEN) em deploy\.env.'
        $e = Ler-Env $EnvArq
    }
    if (-not $e['DEEPSEEK_API_KEY'] -and -not $env:DEEPSEEK_API_KEY) { Aviso 'DEEPSEEK_API_KEY nao definida (nem em deploy\.env nem no Windows): o chat responde so com trechos das fontes.' }
    return $e
}

function Compose([string[]]$args2) {
    & docker compose -f $Compose @args2
}

function Estado-Containers {
    $saida = & docker compose -f $Compose ps --all --format json 2>$null
    $lista = @()
    if (-not $saida) { return $lista }
    $txt = ($saida -join "`n").Trim()
    if ($txt.StartsWith('[')) { $lista = @($txt | ConvertFrom-Json) }
    else { foreach ($l in ($txt -split "`n")) { if ($l.Trim()) { $lista += ($l | ConvertFrom-Json) } } }
    return $lista
}

function Tailscale-Info {
    $r = @{ estado = $null; dns = $null; login = $null }
    $js = & docker compose -f $Compose exec -T ts tailscale status --json 2>$null
    if ($LASTEXITCODE -eq 0 -and $js) {
        try {
            $o = ($js -join "`n") | ConvertFrom-Json
            $r.estado = $o.BackendState
            if ($o.Self -and $o.Self.DNSName) { $r.dns = ([string]$o.Self.DNSName).TrimEnd('.') }
        } catch { }
    }
    if ($r.estado -eq 'NeedsLogin' -or -not $r.estado) {
        $log = (& docker compose -f $Compose logs ts --tail 80 2>$null) -join "`n"
        if ($log -match '(https://login\.tailscale\.com/a/[A-Za-z0-9]+)') { $r.login = $Matches[1] }
    }
    return $r
}

function Docker-Iniciar {
    Titulo 'Docker: Tailscale + site + IA'
    if (-not (Docker-Garantir)) { return $false }
    $e = Env-Garantir
    $args2 = @('up', '-d')
    if ($Reconstruir) { $args2 += '--build'; Dizer '  Reconstruindo as imagens (pode levar alguns minutos)...' }
    Compose $args2
    if ($LASTEXITCODE -ne 0) { Falha 'O docker compose falhou (veja a mensagem acima).'; return $false }
    Dizer '  Esperando os conteineres ficarem saudaveis...'
    $pronto = $false
    for ($i = 0; $i -lt 60; $i++) {
        $c = Estado-Containers
        $ruins = @($c | Where-Object { $_.State -ne 'running' -or ($_.Health -and $_.Health -ne 'healthy') })
        if ($c.Count -ge 3 -and $ruins.Count -eq 0) { $pronto = $true; break }
        Start-Sleep -Seconds 2
    }
    if ($pronto) { Ok 'ts, site e ia no ar e saudaveis.' } else { Aviso 'Algum conteiner ainda nao ficou saudavel; rode ".\tutor.ps1 situacao" ou ".\tutor.ps1 logs site".' }
    $porta = if ($e['TUTOR_PORTA_LOCAL']) { $e['TUTOR_PORTA_LOCAL'] } else { '8081' }
    if (Http-Ok "http://127.0.0.1:$porta/") { Ok "Site dos conteineres respondendo em http://127.0.0.1:$porta/" } else { Aviso "O site ainda nao respondeu em http://127.0.0.1:$porta/ (espere alguns segundos)." }
    $t = Tailscale-Info
    if ($t.estado -eq 'Running' -and $t.dns) {
        Ok "Tailscale conectado. Endereco: https://$($t.dns)/"
        if ($e['TUTOR_ACESSO'] -eq 'privado') { Dizer '        (acesso so da sua rede Tailscale)' } else { Dizer '        (publico, pelo Funnel: qualquer pessoa com o link)' }
        if ($Abrir) { Start-Process "https://$($t.dns)/" }
    } elseif ($t.login) {
        Aviso 'O Tailscale precisa que voce autorize este computador. Abra o link abaixo, entre e autorize; depois rode de novo:'
        Dizer "        $($t.login)" 'White'
    } else {
        Aviso 'O Tailscale ainda esta conectando. Rode ".\tutor.ps1 situacao" em instantes.'
    }
    return $true
}

function Docker-Parar {
    Titulo 'Docker: parando'
    if (-not (Docker-Pronto)) { Aviso 'O Docker nao esta ligado: nada para parar.'; return }
    Compose @('stop')
    if ($LASTEXITCODE -eq 0) { Ok 'Contineres parados (os dados ficam nos volumes; "iniciar" sobe de novo do mesmo ponto).' }
}

# ----------------------------------------------------------------------------- Local
function Php-Cmd {
    if (-not (Get-Command php -ErrorAction SilentlyContinue)) { return $null }
    return (Get-Command php).Source
}
$PhpOpc = @('-d', 'extension=pdo_sqlite', '-d', 'extension=sqlite3')

function Iniciar-Processo([string]$nome, [string]$exe, [string[]]$argv, [int]$porta, [string]$urlTeste) {
    $log = Join-Path $Run "$nome.log"
    $p = Start-Process -FilePath $exe -ArgumentList $argv -WorkingDirectory $Raiz -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $log -RedirectStandardError (Join-Path $Run "$nome.err.log")
    Set-Content -Path (Pid-Arq $nome) -Value $p.Id -Encoding ASCII
    @{ porta = $porta; url = $urlTeste } | ConvertTo-Json | Set-Content -Path (Info-Arq $nome) -Encoding ASCII
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        if (-not (Get-Process -Id $p.Id -ErrorAction SilentlyContinue)) { Falha "$($Nomes[$nome]) parou logo ao subir. Veja data\run\$nome.err.log"; return $false }
        if (Http-Ok $urlTeste 2) { Ok "$($Nomes[$nome]) no ar: $urlTeste"; return $true }
    }
    Aviso "$($Nomes[$nome]) subiu (PID $($p.Id)) mas ainda nao respondeu em $urlTeste. Veja data\run\$nome.err.log"
    return $true
}

function Local-Iniciar {
    Titulo 'Local: servico de IA + site de aulas + app de questoes'
    New-Item -ItemType Directory -Force -Path $Run | Out-Null
    $python = if (Test-Path $Py) { $Py } else { (Get-Command python -ErrorAction SilentlyContinue).Source }
    if (-not $python) { Falha 'Python nao encontrado (esperava .venv\Scripts\python.exe). Crie o ambiente: python -m venv .venv ; .venv\Scripts\pip install -e ".[dev]"'; return }
    $php = Php-Cmd
    if (-not $php) { Aviso 'PHP nao encontrado no PATH: o site de aulas local nao sobe (a IA e o app de questoes sobem).' }

    # segredo entre o site e a IA (o mesmo arquivo do site\iniciar-ia.cmd)
    $tokArq = Join-Path $Raiz 'site\app\ia-token.local'
    if (-not (Test-Path $tokArq)) { Set-Content -Path $tokArq -Value (Segredo-Hex) -Encoding ASCII; Ok 'Criei o segredo local entre o site e a IA (site\app\ia-token.local).' }
    $token = (Get-Content $tokArq | Select-Object -First 1).Trim()

    $portaIa = Porta-Livre 8788
    $portaSite = Porta-Livre 8080
    $portaApp = Porta-Livre 8000
    if ($portaApp -eq $portaSite) { $portaApp = Porta-Livre ($portaApp + 1) }

    if (-not (Vivo 'ia')) {
        $env:TUTOR_AI_TOKEN = $token
        Iniciar-Processo 'ia' $python @('scripts\serve_ai.py', '--port', "$portaIa") $portaIa "http://127.0.0.1:$portaIa/ai/estado" | Out-Null
        $env:TUTOR_AI_TOKEN = $null
    } else { Ok 'Servico de IA ja estava no ar.' }
    $infoIa = if (Test-Path (Info-Arq 'ia')) { Get-Content (Info-Arq 'ia') -Raw | ConvertFrom-Json } else { $null }
    if ($infoIa) { $portaIa = [int]$infoIa.porta }

    if ($php) {
        if (-not (Vivo 'site')) {
            $db = Join-Path $Raiz 'site\database\tutor.sqlite'
            if (-not (Test-Path $db)) {
                Aviso 'O banco do site ainda nao existe: criando. ANOTE a senha do administrador que aparece abaixo.'
                & $php @PhpOpc (Join-Path $Raiz 'site\database\instalar.php')
            }
            & $php @PhpOpc (Join-Path $Raiz 'site\database\migrar.php') *> $null
            & $php @PhpOpc (Join-Path $Raiz 'site\database\atualizar-conteudo.php') *> $null
            $env:TUTOR_IA_URL = "http://127.0.0.1:$portaIa"
            $env:TUTOR_IA_TOKEN = $token
            $env:TUTOR_APP_URL = "http://127.0.0.1:$portaApp/"
            $argv = $PhpOpc + @('-S', "127.0.0.1:$portaSite", '-t', (Join-Path $Raiz 'site\public'), (Join-Path $Raiz 'site\roteador.php'))
            Iniciar-Processo 'site' $php $argv $portaSite "http://127.0.0.1:$portaSite/" | Out-Null
            $env:TUTOR_IA_URL = $null; $env:TUTOR_IA_TOKEN = $null; $env:TUTOR_APP_URL = $null
        } else { Ok 'Site de aulas ja estava no ar.' }
    }
    $infoSite = if (Test-Path (Info-Arq 'site')) { Get-Content (Info-Arq 'site') -Raw | ConvertFrom-Json } else { $null }
    if ($infoSite) { $portaSite = [int]$infoSite.porta }

    if (-not (Vivo 'app')) {
        if (-not (Test-Path (Join-Path $Raiz 'data\db\tutor.db'))) { Aviso 'data\db\tutor.db nao existe: o app de questoes vai subir sem questoes. Veja o README (importar provas).' }
        $env:TUTOR_SITE_URL = "http://127.0.0.1:$portaSite/"
        if ($env:DEEPSEEK_API_KEY) { $env:TUTOR_ENABLE_AI = '1' }
        Iniciar-Processo 'app' $python @('scripts\serve.py', '--port', "$portaApp") $portaApp "http://127.0.0.1:$portaApp/" | Out-Null
        $env:TUTOR_SITE_URL = $null; $env:TUTOR_ENABLE_AI = $null
    } else { Ok 'App de questoes ja estava no ar.' }
    if ($Abrir) {
        foreach ($n in @('site', 'app')) { if (Test-Path (Info-Arq $n)) { Start-Process ((Get-Content (Info-Arq $n) -Raw | ConvertFrom-Json).url) } }
    }
}

function Local-Parar {
    Titulo 'Local: parando'
    $achou = $false
    foreach ($n in @($Local[2], $Local[1], $Local[0])) {
        $pa = Pid-Arq $n
        if (Test-Path $pa) {
            $id = [int](Get-Content $pa | Select-Object -First 1)
            if (Get-Process -Id $id -ErrorAction SilentlyContinue) {
                & taskkill /PID $id /T /F *> $null
                Ok "$($Nomes[$n]) parado (PID $id)."
                $achou = $true
            }
            Remove-Item $pa, (Info-Arq $n) -Force -ErrorAction SilentlyContinue
        }
    }
    if (-not $achou) { Dizer '  Nada deste script estava rodando no modo local.' }
}

# ----------------------------------------------------------------------------- situacao
function Situacao {
    Titulo 'Docker (Tailscale + site + IA)'
    if (-not (Docker-Pronto)) {
        Aviso 'Docker desligado ou nao instalado. Para subir: .\tutor.ps1 iniciar docker'
    } else {
        $e = Ler-Env $EnvArq
        $c = Estado-Containers
        if ($c.Count -eq 0) { Aviso 'Nenhum conteiner criado ainda. Para subir: .\tutor.ps1 iniciar docker' }
        foreach ($x in $c) {
            $h = if ($x.Health) { $x.Health } else { '-' }
            $linha = '  {0,-6} {1,-9} saude: {2}' -f $x.Service, $x.State, $h
            if ($x.State -eq 'running' -and ($h -eq 'healthy' -or $h -eq '-')) { Write-Host $linha -ForegroundColor Green } else { Write-Host $linha -ForegroundColor Yellow }
        }
        if ($c.Count -gt 0) {
            $porta = if ($e['TUTOR_PORTA_LOCAL']) { $e['TUTOR_PORTA_LOCAL'] } else { '8081' }
            if (Http-Ok "http://127.0.0.1:$porta/") { Ok "Site respondendo em http://127.0.0.1:$porta/" } else { Falha "Site nao respondeu em http://127.0.0.1:$porta/" }
            $t = Tailscale-Info
            if ($t.estado -eq 'Running' -and $t.dns) {
                Ok "Tailscale: https://$($t.dns)/"
                if (Http-Ok "https://$($t.dns)/" 8) { Ok 'O endereco responde por HTTPS (daqui; de fora depende do Funnel).' } else { Aviso 'O endereco nao respondeu daqui agora.' }
            } elseif ($t.login) { Aviso "Tailscale pede autorizacao: $($t.login)" }
            else { Aviso "Tailscale: estado $($t.estado)" }
        }
    }
    Titulo 'Local (neste computador)'
    foreach ($n in $Local) {
        if (Vivo $n) {
            $info = Get-Content (Info-Arq $n) -Raw | ConvertFrom-Json
            $ok = Http-Ok $info.url 3
            $linha = '  {0,-16} PID {1,-7} {2}' -f $Nomes[$n], (Get-Content (Pid-Arq $n) | Select-Object -First 1), $info.url
            if ($ok) { Write-Host $linha -ForegroundColor Green } else { Write-Host "$linha  (nao respondeu)" -ForegroundColor Yellow }
        } else {
            Dizer ('  {0,-16} parado' -f $Nomes[$n]) 'DarkGray'
        }
    }
    Dizer ''
    Dizer 'Comandos: .\tutor.ps1 iniciar | parar | situacao | logs [site|ia|ts] | automatico' 'DarkGray'
}

function Logs {
    $svc = if ($Alvo -in @('site', 'ia', 'ts')) { $Alvo } else { '' }
    if (-not (Docker-Pronto)) { Falha 'Docker desligado.'; return }
    if ($svc) { Compose @('logs', '--tail', '60', $svc) } else { Compose @('logs', '--tail', '40') }
}

function Automatico {
    $nome = 'TutorEnemDocker'
    if ($Remover) {
        & schtasks /Delete /TN $nome /F *> $null
        if ($LASTEXITCODE -eq 0) { Ok 'Inicio automatico removido.' } else { Aviso 'Nao havia inicio automatico configurado.' }
        return
    }
    $cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Raiz\tutor.ps1`" iniciar docker"
    & schtasks /Create /TN $nome /SC ONLOGON /TR $cmd /RL LIMITED /F *> $null
    if ($LASTEXITCODE -eq 0) {
        Ok 'Pronto: ao entrar no Windows, os conteineres sobem sozinhos (e o Docker Desktop abre se estiver fechado).'
        Dizer '  Para desfazer: .\tutor.ps1 automatico -Remover'
        Dizer '  Dica: no Docker Desktop, ligue "Start Docker Desktop when you sign in" para ele abrir mais cedo.'
    } else { Falha 'Nao consegui criar a tarefa agendada (tente abrir o PowerShell como a mesma pessoa que usa o computador).' }
}

# ----------------------------------------------------------------------------- principal
if ($Alvo -notin @('tudo', 'docker', 'local', 'site', 'ia', 'ts')) { Falha "Alvo invalido: $Alvo (use tudo, docker ou local)"; exit 2 }
Set-Location $Raiz
switch ($Acao) {
    'iniciar' {
        $fez = $false
        if ($Alvo -in @('tudo', 'docker')) { $fez = (Docker-Iniciar) }
        if ($Alvo -in @('tudo', 'local')) { Local-Iniciar }
        Titulo 'Resumo'
        Situacao
    }
    'parar' {
        if ($Alvo -in @('tudo', 'local')) { Local-Parar }
        if ($Alvo -in @('tudo', 'docker')) { Docker-Parar }
    }
    'situacao' { Situacao }
    'logs' { Logs }
    'automatico' { Automatico }
}
