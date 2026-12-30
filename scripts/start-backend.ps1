. "$PSScriptRoot\common.ps1"
if (-not (Test-Path $Python)) { throw 'Run scripts\setup.ps1 first.' }
Push-Location "$Root\backend"
try {
    Write-Host 'Starting MediVault API with local settings. Press Ctrl+C to stop.'
    Invoke-CheckedCommand $Python -m app.main
} finally { Pop-Location }
