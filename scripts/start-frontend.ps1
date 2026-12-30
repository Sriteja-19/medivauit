. "$PSScriptRoot\common.ps1"
Push-Location "$Root\frontend"
try {
    Write-Host 'MediVault AI at http://localhost:3000 - press Ctrl+C to stop.'
    Invoke-CheckedCommand npm.cmd run dev
} finally { Pop-Location }
