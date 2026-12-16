<#
Start Privacy Mirror and open it in the browser. Ctrl+C stops it.
  scripts\start.ps1 [-Port 8766] [-NoBrowser]
#>
param([int]$Port = 0, [switch]$NoBrowser)
. (Join-Path $PSScriptRoot 'common.ps1')
Import-DotEnv
if ($Port) { $env:PM_PORT = "$Port" }
$used = if ($env:PM_PORT) { [int]$env:PM_PORT } else { 8765 }

if (-not (Test-Path $Python)) { Stop-WithMessage 'Not installed yet. Run scripts\setup.ps1 first.' }
if (-not (Test-Path (Join-Path $Root 'frontend\dist\index.html'))) { Stop-WithMessage 'The interface is not built. Run scripts\setup.ps1 first.' }
if (Get-NetTCPConnection -LocalPort $used -State Listen -ErrorAction SilentlyContinue) {
    Stop-WithMessage "Port $used is already in use. Privacy Mirror may already be running at http://127.0.0.1:$used, or choose another port with -Port."
}
$url = "http://127.0.0.1:$used"
Write-Host "Privacy Mirror: $url   (Ctrl+C to stop)" -ForegroundColor Green
if (-not $NoBrowser) {
    Start-Job -ScriptBlock {
        param($url)
        foreach ($i in 1..60) {
            try { Invoke-WebRequest "$url/api/v1/health" -UseBasicParsing -TimeoutSec 2 | Out-Null; Start-Process $url; return } catch { Start-Sleep -Milliseconds 500 }
        }
    } -ArgumentList $url | Out-Null
}
Push-Location (Join-Path $Root 'backend')
try { & $Python -m app.main } finally { Pop-Location }
exit $LASTEXITCODE
