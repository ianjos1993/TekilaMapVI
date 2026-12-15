# Tekila Map - agente de build.
#
# Fica rodando escondido e observa a pasta do projeto. Quando aparece o arquivo
# ".build-request", executa o build pedido e grava o resultado em ".build-status".
# So aceita os pedidos abaixo; o conteudo do arquivo nunca vira comando.
#
#   install   compila e instala no VODKA (espera o jogo fechar para copiar o .asi)
#   release   gera dist\ (instalador, zip manual, SHA-256)
#   both      os dois
#
# Iniciar: start-build-agent.vbs   |   Parar: apague o arquivo ".build-agent.lock"

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$request = Join-Path $root '.build-request'
$status = Join-Path $root '.build-status'
$lock = Join-Path $root '.build-agent.lock'

function Write-Status([string]$text) {
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Set-Content -LiteralPath $status -Value "$stamp $text" -Encoding utf8
}

function Test-GameRunning {
    return [bool](Get-Process -Name 'vodka', 'game_scarlett_master' -ErrorAction SilentlyContinue)
}

function Invoke-Bat([string]$name) {
    $bat = Join-Path $root $name
    # Wait for cmd.exe only: Start-Process -Wait would also wait for MSBuild's
    # reusable worker nodes, which stay alive for minutes after the build.
    $env:MSBUILDDISABLENODEREUSE = '1'
    $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"$bat`" silent" -WorkingDirectory $root `
        -WindowStyle Hidden -PassThru
    $p.WaitForExit()
    return $p.ExitCode
}

# One agent per project folder.
if (Test-Path -LiteralPath $lock) {
    $old = Get-Content -LiteralPath $lock -ErrorAction SilentlyContinue
    if ($old -and (Get-Process -Id ([int]$old) -ErrorAction SilentlyContinue)) { exit 0 }
}
Set-Content -LiteralPath $lock -Value $PID
Write-Status 'agente iniciado'

$pendingInstall = $false
while (Test-Path -LiteralPath $lock) {
    if (Test-Path -LiteralPath $request) {
        $mode = (Get-Content -LiteralPath $request -TotalCount 1 -ErrorAction SilentlyContinue)
        Remove-Item -LiteralPath $request -Force -ErrorAction SilentlyContinue
        $mode = "$mode".Trim().ToLowerInvariant()
        if ($mode -notin @('install', 'release', 'both')) {
            Write-Status "pedido ignorado: '$mode'"
        } else {
            if ($mode -in @('release', 'both')) {
                Write-Status 'gerando release...'
                $code = Invoke-Bat 'make-release.bat'
                Write-Status ("release " + $(if ($code -eq 0) { 'ok' } else { "falhou ($code), veja release-log.txt" }))
            }
            if ($mode -in @('install', 'both')) { $pendingInstall = $true }
        }
    }
    if ($pendingInstall) {
        if (Test-GameRunning) {
            Write-Status 'build pronto para instalar: aguardando o jogo fechar'
        } else {
            $pendingInstall = $false
            Write-Status 'compilando e instalando...'
            $code = Invoke-Bat 'build-and-install.bat'
            Write-Status ("install " + $(if ($code -eq 0) { 'ok' } else { "falhou ($code), veja build-log.txt" }))
        }
    }
    Start-Sleep -Seconds 3
}
