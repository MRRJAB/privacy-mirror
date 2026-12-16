<#
Install Privacy Mirror inside this folder. No administrator rights, no system-wide change, no existing file overwritten.
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1                  asks before downloading the models
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Models Yes|No   does not ask
#>
param([ValidateSet('Ask', 'Yes', 'No')][string]$Models = 'Ask')
. (Join-Path $PSScriptRoot 'common.ps1')

$base = $null
foreach ($candidate in @(@('py', '-3.12'), @('py', '-3.13'), @('python'), @('python3'))) {
    $command, $rest = $candidate
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) { continue }
    try { $version = & $command @($rest | Where-Object { $_ }) -c "import sys; print('%d.%d' % sys.version_info[:2])" } catch { continue }
    if ($LASTEXITCODE -eq 0 -and $version -in '3.12', '3.13') { $base = $candidate; break }
}
if (-not (Test-Path $Python) -and -not $base) { Stop-WithMessage 'Python 3.12 or 3.13 is required: https://www.python.org/downloads/' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Stop-WithMessage 'Node.js 22 or later is required: https://nodejs.org/' }
$node = [int]((node -p 'process.versions.node').Split('.')[0])
if ($node -lt 22) { Stop-WithMessage "Node.js 22 or later is required, found version $node." }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host 'FFmpeg was not found: everything works except Video Protection. Install it later if you need it.' -ForegroundColor Yellow
}

if (-not (Test-Path $Python)) {
    $command, $rest = $base
    Invoke-Step 'Create the Python environment in backend\.venv' { & $command @($rest | Where-Object { $_ }) -m venv $Venv }
}
$pip = (& $Python -c "import importlib.util as u; print(bool(u.find_spec('pip')))")
if ($pip -ne 'True') { Invoke-Step 'Add pip to the environment' { & $Python -m ensurepip } }
Invoke-Step 'Install the Python packages (pinned and checked by hash)' {
    & $Python -m pip install --disable-pip-version-check --quiet --require-hashes -r (Join-Path $Root 'backend\requirements.lock')
}
Push-Location (Join-Path $Root 'frontend')
try {
    Invoke-Step 'Install the interface packages' { npm ci --no-fund }
    Invoke-Step 'Build the interface' { npm run build --silent }
} finally { Pop-Location }

if ($Models -eq 'No') { Write-Host "`nModels skipped. Names and faces are not detected until you run scripts\download_models.py." -ForegroundColor Yellow }
else {
    $arguments = @((Join-Path $Root 'scripts\download_models.py')); if ($Models -eq 'Yes') { $arguments += '--yes' }
    Write-Host "`n== Optional models" -ForegroundColor Cyan
    & $Python @arguments
    if ($LASTEXITCODE -ne 0) { Write-Host 'Without these models, names and faces are not detected. The application says so on every result.' -ForegroundColor Yellow }
}
Write-Host "`nReady. Start with: powershell -ExecutionPolicy Bypass -File scripts\start.ps1" -ForegroundColor Green
exit 0
