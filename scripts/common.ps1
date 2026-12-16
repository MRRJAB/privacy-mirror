# Shared by setup.ps1, start.ps1 and test.ps1. Nothing here needs administrator rights.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root 'backend\.venv'
$Python = Join-Path $Venv 'Scripts\python.exe'

function Stop-WithMessage([string]$Text) { Write-Host "ERROR: $Text" -ForegroundColor Red; exit 1 }
function Invoke-Step([string]$Name, [scriptblock]$Action) {
    Write-Host "`n== $Name" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage "$Name failed (exit code $LASTEXITCODE). Read the message above." }
}
function Import-DotEnv {
    $file = Join-Path $Root '.env'
    if (-not (Test-Path $file)) { return }
    foreach ($line in Get-Content $file) {
        if ($line -match '^\s*(PM_[A-Z_]+)\s*=\s*(.+?)\s*$' -and -not (Test-Path "env:$($Matches[1])")) {
            Set-Item "env:$($Matches[1])" $Matches[2]
        }
    }
}
