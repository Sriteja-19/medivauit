. "$PSScriptRoot\common.ps1"
Push-Location "$Root\backend"
try {
    Invoke-CheckedCommand $Python -m pytest
    Invoke-CheckedCommand $Python -m ruff check .
    Invoke-CheckedCommand $Python -m ruff format --check .
} finally { Pop-Location }
Push-Location "$Root\frontend"
try {
    Invoke-CheckedCommand npm.cmd run lint
    Invoke-CheckedCommand npm.cmd run typecheck
    Invoke-CheckedCommand npm.cmd run build
} finally { Pop-Location }
Write-Host 'All checks passed.'
