# Manual, synthetic release gate. Never publish or change the installed service.
. "$PSScriptRoot\common.ps1"
& "$PSScriptRoot\test.ps1"
Push-Location "$Root\backend"
try {
    Invoke-CheckedCommand $Python -u rehearse_release.py
} finally { Pop-Location }
Write-Host 'Synthetic gate passed. Live release remains blocked.'
