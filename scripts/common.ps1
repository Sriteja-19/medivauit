$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root 'backend\.venv\Scripts\python.exe'
$env:NEXT_TELEMETRY_DISABLED = '1'
foreach ($folder in 'git\cmd','node-v24.24.0-win-x64','python\tools') {
    $local = Join-Path $Root ".tools\$folder"
    if (Test-Path -LiteralPath $local) { $env:Path = "$local;$env:Path" }
}

function Invoke-CheckedCommand {
    param([string]$Program)
    & $Program @args
    if ($LASTEXITCODE -ne 0) { throw "$Program $args failed ($LASTEXITCODE)" }
}

