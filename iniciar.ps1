# Sobe o FinSight AI no Windows SEM Docker: API + worker + interface, e abre o navegador.
# Uso (na pasta do projeto):  .\iniciar.ps1
# Requisitos: Python 3.12 com uv (https://docs.astral.sh/uv/) e Node 22+.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

foreach ($tool in 'uv', 'node', 'npm') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Falta instalar: $tool. Veja a secao 'Instalacao' do README." -ForegroundColor Red
        exit 1
    }
}

# Primeira execucao: cria o .env com um segredo novo. A IA comeca simulada; a chave real vai em Configuracoes.
if (-not (Test-Path "$root\backend\.env")) {
    $bytes = New-Object byte[] 48
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret = [Convert]::ToBase64String($bytes)
    @("FINSIGHT_JWT_SECRET=$secret", "FINSIGHT_DEFAULT_LLM_PROVIDER=mock") | Set-Content -Encoding ascii "$root\backend\.env"
    Write-Host "Criei backend\.env. A IA comeca simulada: coloque sua chave em Configuracoes." -ForegroundColor Yellow
}

Write-Host "Instalando dependencias (so demora na primeira vez)..." -ForegroundColor Cyan
Push-Location "$root\backend"; uv sync; Pop-Location
if (-not (Test-Path "$root\frontend\node_modules")) { Push-Location "$root\frontend"; npm install; Pop-Location }

Write-Host "Iniciando a API (a primeira vez pode levar alguns minutos)..." -ForegroundColor Cyan
$api = Start-Process -PassThru -WindowStyle Minimized -WorkingDirectory "$root\backend" -FilePath uv -ArgumentList 'run', 'python', 'scripts/run_local.py', '--worker'
$web = Start-Process -PassThru -WindowStyle Minimized -WorkingDirectory "$root\frontend" -FilePath npm.cmd -ArgumentList 'run', 'dev'

$ready = $false
for ($i = 0; $i -lt 120 -and -not $ready; $i++) {
    try { $ready = (Invoke-RestMethod 'http://localhost:8000/readyz' -TimeoutSec 3).status -eq 'ok' } catch { Start-Sleep -Seconds 3 }
}
if (-not $ready) { Write-Host "A API demorou demais. Veja a janela minimizada dela." -ForegroundColor Red }

Start-Process 'http://localhost:5173'
Write-Host "`nFinSight rodando em http://localhost:5173  (API em http://localhost:8000)" -ForegroundColor Green
Write-Host "Aperte Enter para encerrar tudo."
[void](Read-Host)
foreach ($p in $api, $web) { if ($p -and -not $p.HasExited) { & taskkill /PID $p.Id /T /F | Out-Null } }
