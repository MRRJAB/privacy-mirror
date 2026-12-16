<#
Run every check. Tests that need a missing component are reported as skipped, never as passed.
  scripts\test.ps1 [-Fast] [-Llm] [-Browser msedge|chrome]
    -Fast     leaves out the tests that need the real models, and the browser tests
    -Llm      adds the test that calls a local Ollama model
    -Browser  uses an installed browser instead of the one downloaded by "npx playwright install chromium"
#>
param([switch]$Fast, [switch]$Llm, [string]$Browser = '')
. (Join-Path $PSScriptRoot 'common.ps1')
if (-not (Test-Path $Python)) { Stop-WithMessage 'Not installed yet. Run scripts\setup.ps1 first.' }

$filter = if ($Fast) { 'not models and not video and not llm' } elseif ($Llm) { 'llm or not llm' } else { 'not llm' }
Push-Location (Join-Path $Root 'backend')
try {
    Invoke-Step 'Backend style' { & $Python -m ruff check . ..\scripts ..\datasets ..\benchmarks --config pyproject.toml }
    Invoke-Step 'Backend tests' { & $Python -m pytest -q -rs -m $filter }
} finally { Pop-Location }
Push-Location (Join-Path $Root 'frontend')
try {
    Invoke-Step 'Types' { npm run typecheck --silent }
    Invoke-Step 'Interface style' { npm run lint --silent }
    Invoke-Step 'Interface tests' { npm test --silent }
    Invoke-Step 'Build' { npm run build --silent }
    if (-not $Fast) {
        if ($Browser) { $env:PM_E2E_CHANNEL = $Browser }
        Invoke-Step 'Browser tests' { npx playwright test }
        Invoke-Step 'Website build' { npm run site:build --silent }
        Invoke-Step 'Website tests' { npm run site:test --silent }
    }
} finally { Pop-Location }
Write-Host "`nAll checks passed." -ForegroundColor Green
exit 0
