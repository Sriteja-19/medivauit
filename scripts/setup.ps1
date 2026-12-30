. "$PSScriptRoot\common.ps1"
Invoke-CheckedCommand git --version
Invoke-CheckedCommand node -e "if(process.versions.node.split('.')[0] !== '24') process.exit(1)"
Invoke-CheckedCommand npm.cmd --version
$check = "import sys; print(sys.version); sys.exit(sys.version_info[:2] != (3,14))"
if (-not (Test-Path $Python)) {
    Invoke-CheckedCommand python -c $check
    Invoke-CheckedCommand python -m venv "$Root\backend\.venv"
}
Invoke-CheckedCommand $Python -c $check
Invoke-CheckedCommand $Python -m pip install --only-binary=:all: -r "$Root\backend\requirements\dev.txt"
Invoke-CheckedCommand $Python -m pip check
Push-Location "$Root\frontend"
try {
    Invoke-CheckedCommand npm.cmd install --no-fund --strict-peer-deps
} finally { Pop-Location }
Write-Host 'MediVault AI setup complete.'
