$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
Set-Location $project
$python = Join-Path $project '.venv\Scripts\python.exe'
if (-not (Test-Path .env)) { throw 'Run scripts/setup.ps1 first.' }
$ports = & $python -c "from agentvault.config import Settings; s=Settings(); print(s.app_port,s.dashboard_port)"
if ($LASTEXITCODE -ne 0) { throw 'Invalid settings.' }
$apiPort,$uiPort = $ports.Split(' ')
if (Test-Path data/supervisor.json) {
    $owner = Get-Content data/supervisor.json -Raw | ConvertFrom-Json
    if (Get-Process -Id $owner.pid -ErrorAction SilentlyContinue) { throw 'Supervisor record in use. Inspect logs or use stop_all.' }
    Move-Item -LiteralPath data/supervisor.json -Destination ("data/interrupted-" + [Guid]::NewGuid().ToString() + ".json")
}
$p = Start-Process -FilePath $python -ArgumentList '-m','scripts.host','all' -WorkingDirectory $project -WindowStyle Hidden -RedirectStandardOutput (Join-Path $project 'data/startup.log') -RedirectStandardError (Join-Path $project 'data/startup-errors.log') -PassThru
$until = [DateTime]::UtcNow.AddSeconds(75)
while ([DateTime]::UtcNow -lt $until) {
    if ($p.HasExited) { throw 'Startup failed. Inspect data/startup-errors.log.' }
    if (Test-Path data/supervisor.json) {
        try {
            $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$apiPort/health/ready"
            $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$uiPort/_stcore/health"
            Write-Output "Dashboard http://127.0.0.1:$uiPort   API http://127.0.0.1:$apiPort/docs"
            exit 0
        } catch { Write-Verbose 'Waiting for loopback services.' }
    }
    Start-Sleep -Milliseconds 300
}
throw 'Readiness timeout. Inspect data/startup-errors.log.'


